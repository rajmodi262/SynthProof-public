"""One parser for every multipart body this service accepts, entirely in memory (D-SPOOL, T14, T26).

WHY. Starlette's form parser spools any file part over 1 MB to a temporary file on disk, so an
upload of a sensitive table larger than that was written to the filesystem -- the exact habit the
upload store exists to avoid (T14 said "nothing written to disk", and for files over 1 MB it was
not true). FastAPI's 422 handler, reached when a File() or Form() parameter fails validation,
echoes the offending `input`. This module replaces both for the routes that take tables:

  * the body is read from the ASGI stream into bounded `bytearray`s; no temporary file, no
    SpooledTemporaryFile, nothing on disk;
  * every field has its own cap, the body as a whole has one, and the number of parts has one;
    a body that passes a cap is refused as soon as it does, not after it is read;
  * unknown, duplicate and missing fields are refused;
  * every error is a fixed string: it never contains a field name the caller chose, a filename,
    content, or the text of a parser exception; and nothing is logged (python-multipart's own
    warnings, which can quote a byte of the body, are routed to a silenced logger);
  * a body being read is bounded in TIME and in NUMBER as well as in size (F3 review): it must
    arrive within `READ_TIMEOUT_S` (408 otherwise, however slowly it trickles), and at most
    `MAX_READS_IN_FLIGHT` bodies, `MAX_READS_PER_CALLER` of them from one caller, are being read
    at once (429 otherwise). Without these a body that never sent its closing boundary held its
    bytes in RAM for as long as the connection stayed open, and one caller could open hundreds.
    Held in memory at once: at most `MAX_READS_IN_FLIGHT` bodies, each under its own cap.

A route that uses it declares no File() or Form() parameter, so FastAPI never parses the body.
`openapi_body` keeps the OpenAPI document describing the body the route actually reads.
"""

import logging
import threading
from collections import Counter
from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Mapping, Optional, cast

import anyio
from fastapi import HTTPException, Request
from python_multipart.multipart import MultipartParser, parse_options_header

MB = 1024 * 1024
# Room for boundaries and part headers on top of the content caps, in the Content-Length check.
ENVELOPE_SLACK = 64 * 1024
MAX_PART_HEADER_BYTES = 8 * 1024
# A whole body must arrive within this many seconds, however it is paced. 52 MB (the largest
# body any route takes) in 60 s needs under 1 MB/s.
READ_TIMEOUT_S = 60.0
MAX_READS_IN_FLIGHT = 8
MAX_READS_PER_CALLER = 2

# python-multipart logs parse problems with a byte of the offending input in the message.
_SILENT = logging.getLogger("synthproof.api.memory_form.parser")
_SILENT.propagate = False
_SILENT.disabled = True
_SILENT.addHandler(logging.NullHandler())

# Component schemas for the multipart bodies routes read through this module, keyed by name.
# create_app's OpenAPI hook adds them to the document (main._openapi_with_stream_frames).
MULTIPART_BODIES: Dict[str, Dict[str, Any]] = {}

UNSUPPORTED = "Send multipart/form-data."
MALFORMED = "Could not read the multipart form."
UNKNOWN_FIELD = "The form has a field this endpoint does not accept."
DUPLICATE_FIELD = "The form repeats a field."
TOO_MANY_PARTS = "The form has too many parts."
NOT_A_FILE = "A field that must be a file was sent as text."
TOO_LARGE = "Request body too large."
TOO_SLOW_BODY = "The upload did not arrive in time and was stopped; try again."
TOO_MANY_READS = "Too many uploads are arriving from you at once; wait for one to finish."
SERVER_BUSY = "Too many uploads are arriving on this server; try again shortly."
RETRY_AFTER = {"Retry-After": "5"}


class InFlight:
    """Counts what is in flight, in all and per key, under two caps. Thread-safe.

    `try_enter(key)` returns None when it entered, or which cap refused it ("total" or "key");
    every successful entry must be matched by exactly one `leave(key)`.
    """

    def __init__(self, total: Optional[int], per_key: Optional[int]):
        self.total = total
        self.per_key = per_key
        self._by_key: Counter = Counter()
        self._lock = threading.Lock()

    def try_enter(self, key: str) -> Optional[str]:
        with self._lock:
            if self.total is not None and sum(self._by_key.values()) >= self.total:
                return "total"
            if self.per_key is not None and self._by_key[key] >= self.per_key:
                return "key"
            self._by_key[key] += 1
            return None

    def leave(self, key: str) -> None:
        with self._lock:
            self._by_key[key] -= 1
            if self._by_key[key] <= 0:
                del self._by_key[key]

    def in_flight(self, key: Optional[str] = None) -> int:
        with self._lock:
            return sum(self._by_key.values()) if key is None else self._by_key[key]


# The multipart bodies being read on this instance, by caller (`security.limit_key`).
_READS = InFlight(total=MAX_READS_IN_FLIGHT, per_key=MAX_READS_PER_CALLER)


@dataclass(frozen=True)
class MemoryPart:
    """One form part, held in memory. `filename` is None for a text field."""

    name: str
    filename: Optional[str]
    content_type: Optional[str]
    data: bytes

    def text(self) -> str:
        return self.data.decode("utf-8")


def _mb(n: int) -> str:
    return f"{n // MB} MB" if n >= MB else f"{max(1, n // 1024)} KB"


class _FormError(Exception):
    def __init__(self, status: int, detail: str):
        self.status = status
        self.detail = detail


class _Collector:
    """python-multipart callbacks that fill bounded bytearrays and enforce every cap."""

    def __init__(self, limits, file_fields, max_parts):
        self.limits = limits
        self.file_fields = file_fields
        self.max_parts = max_parts
        self.parts: List[MemoryPart] = []
        self.seen: set = set()
        self._count = 0
        self._header_name = bytearray()
        self._header_value = bytearray()
        self._header_bytes = 0
        self._headers: Dict[bytes, bytes] = {}
        self._name: Optional[str] = None
        self._filename: Optional[str] = None
        self._data = bytearray()
        self._cap = 0

    def on_part_begin(self) -> None:
        self._count += 1
        if self._count > self.max_parts:
            raise _FormError(400, TOO_MANY_PARTS)
        self._headers = {}
        self._header_bytes = 0
        self._name = None
        self._filename = None
        self._data = bytearray()

    def _header_size(self, n: int) -> None:
        self._header_bytes += n
        if self._header_bytes > MAX_PART_HEADER_BYTES:
            raise _FormError(400, MALFORMED)

    def on_header_field(self, data: bytes, start: int, end: int) -> None:
        self._header_size(end - start)
        self._header_name += data[start:end]

    def on_header_value(self, data: bytes, start: int, end: int) -> None:
        self._header_size(end - start)
        self._header_value += data[start:end]

    def on_header_end(self) -> None:
        self._headers[bytes(self._header_name).lower()] = bytes(self._header_value)
        self._header_name = bytearray()
        self._header_value = bytearray()

    def on_headers_finished(self) -> None:
        disposition = self._headers.get(b"content-disposition")
        if disposition is None:
            raise _FormError(400, MALFORMED)
        _, options = parse_options_header(disposition)
        raw_name = options.get(b"name")
        if raw_name is None:
            raise _FormError(400, MALFORMED)
        try:
            name = raw_name.decode("utf-8")
        except UnicodeDecodeError:
            raise _FormError(400, UNKNOWN_FIELD) from None
        if name not in self.limits:
            raise _FormError(400, UNKNOWN_FIELD)
        if name in self.seen:
            raise _FormError(400, DUPLICATE_FIELD)
        self.seen.add(name)
        raw_filename = options.get(b"filename")
        if raw_filename is None and name in self.file_fields:
            raise _FormError(400, NOT_A_FILE)
        self._name = name
        self._filename = (
            None if raw_filename is None else raw_filename.decode("utf-8", errors="replace")
        )
        self._cap = self.limits[name]

    def on_part_data(self, data: bytes, start: int, end: int) -> None:
        if len(self._data) + (end - start) > self._cap:
            raise _FormError(413, f"{self._name} exceeds {_mb(self._cap)}")
        self._data += data[start:end]

    def on_part_end(self) -> None:
        if self._name is None:
            raise _FormError(400, MALFORMED)
        ctype = self._headers.get(b"content-type")
        self.parts.append(
            MemoryPart(
                name=self._name,
                filename=self._filename,
                content_type=None if ctype is None else ctype.decode("latin-1"),
                data=bytes(self._data),
            )
        )
        self._data = bytearray()

    def callbacks(self) -> Dict[str, Any]:
        return {
            "on_part_begin": self.on_part_begin,
            "on_part_data": self.on_part_data,
            "on_part_end": self.on_part_end,
            "on_header_field": self.on_header_field,
            "on_header_value": self.on_header_value,
            "on_header_end": self.on_header_end,
            "on_headers_finished": self.on_headers_finished,
        }


def require_multipart(request: Request) -> bytes:
    """The multipart boundary of the request, or a 415."""
    ctype = request.headers.get("content-type", "")
    kind, params = parse_options_header(ctype)
    if kind != b"multipart/form-data":
        raise HTTPException(415, UNSUPPORTED)
    boundary = params.get(b"boundary")
    if not boundary or len(boundary) > 200:
        raise HTTPException(415, UNSUPPORTED)
    return boundary


async def read_form_in_memory(
    request: Request,
    *,
    caller: str,
    limits: Mapping[str, int],
    required: Iterable[str] = (),
    file_fields: Optional[Iterable[str]] = None,
    max_total: Optional[int] = None,
    max_parts: Optional[int] = None,
) -> Dict[str, MemoryPart]:
    """The form's parts by field name, read into memory under every cap.

    `limits` maps each accepted field to its maximum content size in bytes; any other field is a
    400. `file_fields` (default: the required fields) must carry a filename. `max_total` caps the
    sum of the parts' content (default: the sum of `limits`); `max_parts` the number of parts
    (default: the number of fields). Every refusal is an HTTPException with a fixed detail.

    `caller` is the rate-limit bucket of whoever sends the body (`security.limit_key`): the read
    counts against that caller's `MAX_READS_PER_CALLER` and the instance's `MAX_READS_IN_FLIGHT`
    while it lasts (429 when either is full), and is cut off at `READ_TIMEOUT_S` (408).
    """
    boundary = require_multipart(request)
    required = set(required)
    files = required if file_fields is None else set(file_fields)
    total_cap = sum(limits.values()) if max_total is None else max_total
    part_cap = len(limits) if max_parts is None else max_parts

    declared = request.headers.get("content-length")
    if declared is not None:
        try:
            length = int(declared)
        except ValueError:
            raise HTTPException(400, MALFORMED) from None
        if length > total_cap + ENVELOPE_SLACK:
            raise HTTPException(413, f"{TOO_LARGE} At most {_mb(total_cap)} in all.")

    refused = _READS.try_enter(caller)
    if refused is not None:
        detail = TOO_MANY_READS if refused == "key" else SERVER_BUSY
        raise HTTPException(429, detail, headers=RETRY_AFTER)
    collector = _Collector(dict(limits), files, part_cap)
    parser = MultipartParser(boundary, cast(Any, collector.callbacks()))
    parser.logger = _SILENT  # never log a byte of the body
    received = 0
    try:
        with anyio.fail_after(READ_TIMEOUT_S):
            async for chunk in request.stream():
                received += len(chunk)
                if received > total_cap + ENVELOPE_SLACK:
                    raise _FormError(413, f"{TOO_LARGE} At most {_mb(total_cap)} in all.")
                if chunk:
                    parser.write(chunk)
        parser.finalize()
    except TimeoutError:
        collector.parts.clear()
        raise HTTPException(408, TOO_SLOW_BODY) from None
    except _FormError as exc:
        raise HTTPException(exc.status, exc.detail) from None
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(400, MALFORMED) from None
    finally:
        _READS.leave(caller)

    if sum(len(p.data) for p in collector.parts) > total_cap:
        raise HTTPException(413, f"{TOO_LARGE} At most {_mb(total_cap)} in all.")
    out = {p.name: p for p in collector.parts}
    for name in sorted(required):
        if name not in out:
            raise HTTPException(400, f"The form needs the field {name!r}.")
    return out


def openapi_body(component: str, schema: Dict[str, Any]) -> Dict[str, Any]:
    """`openapi_extra` describing a multipart body by a named component, registered here."""
    MULTIPART_BODIES[component] = {**schema, "title": component, "type": "object"}
    return {
        "requestBody": {
            "content": {
                "multipart/form-data": {"schema": {"$ref": f"#/components/schemas/{component}"}}
            },
            "required": True,
        }
    }


FILE_FIELD = {"contentMediaType": "application/octet-stream", "type": "string"}
