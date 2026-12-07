"""Server-sent-event serialisation, shared by the run stream and the job event streams.

Moved out of `routes/run.py` (2026-11) so the job registry (`api/jobs.py`) can serialise each
event ONCE, when it is produced, and replay the stored string -- never re-running anything.
`routes/run.py` re-exports `_json_default` and `_sse` for existing callers.
"""

import json
from typing import Any, Optional

import numpy as np


def _json_default(o: Any):
    """Serialises numpy scalars as NUMBERS, and refuses anything else.

    `default=str` would quietly turn a `numpy.float64` into a quoted string, so the console
    would receive "0.093" where it expects 0.093 and render it without complaint. In a
    project whose whole argument is that reported numbers must be trustworthy, a silent
    type coercion in the transport is exactly the wrong failure mode — so unknown types
    raise instead.
    """
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, np.bool_):
        return bool(o)
    raise TypeError(
        f"{type(o).__name__} is not JSON-serialisable; convert it explicitly rather than "
        "letting it reach the console as a string."
    )


def _finite(o: Any) -> Any:
    """NaN and infinity as null. `json.dumps` writes them as bare `NaN`/`Infinity`, which is not
    JSON: the console's `JSON.parse` rejected the whole done frame and the run hung on "Abort"
    forever whenever one attack did not apply (linkability on a 3-column table, found
    2026-11-04). A measurement that does not apply is null, never NaN."""
    if isinstance(o, dict):
        return {k: _finite(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_finite(v) for v in o]
    if isinstance(o, (float, np.floating)):
        return float(o) if np.isfinite(o) else None
    return o


def dumps(payload: dict) -> str:
    """One event's JSON body. allow_nan=False: anything _finite missed fails here, loudly,
    instead of in the browser."""
    return json.dumps(_finite(payload), default=_json_default, allow_nan=False)


def sse_frame(event: str, body: str, event_id: Optional[int] = None) -> str:
    """An SSE frame from an already-serialised body. `id:` comes after `event:`, so a frame
    still starts with 'event: <name>' (tests/test_upload_domain.py reads the first line)."""
    head = f"event: {event}\n" + (f"id: {event_id}\n" if event_id is not None else "")
    return f"{head}data: {body}\n\n"


def _sse(event: str, payload: dict) -> str:
    return sse_frame(event, dumps(payload))
