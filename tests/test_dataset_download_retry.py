"""The dataset downloader retries a transient failure and nothing else.

CI lost whole test jobs to a single 503 or timeout from a dataset host (Texas, 2026-11-05).
"""

import io
import urllib.error

import pytest

from synthproof.data.datasets import _source


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def _fake(monkeypatch, outcomes):
    calls = []

    def urlopen(url, timeout):
        calls.append(url)
        out = outcomes[len(calls) - 1]
        if isinstance(out, BaseException):
            raise out
        return _Resp(out)

    monkeypatch.setattr(_source.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(_source.time, "sleep", lambda s: None)
    return calls


def _http(code):
    return urllib.error.HTTPError("https://x", code, "err", {}, None)  # type: ignore[arg-type]


def test_a_timeout_then_a_503_then_success_returns_the_bytes(monkeypatch):
    calls = _fake(monkeypatch, [TimeoutError("slow"), _http(503), b"data"])
    assert _source._download("https://x") == b"data"
    assert len(calls) == 3


def test_a_404_is_not_retried(monkeypatch):
    calls = _fake(monkeypatch, [_http(404), b"never"])
    with pytest.raises(urllib.error.HTTPError):
        _source._download("https://x")
    assert len(calls) == 1


def test_the_last_transient_failure_is_raised(monkeypatch):
    calls = _fake(monkeypatch, [_http(503), _http(503), _http(503)])
    with pytest.raises(urllib.error.HTTPError):
        _source._download("https://x")
    assert len(calls) == 3


def test_fetched_bytes_are_still_checksum_verified(monkeypatch, tmp_path):
    _fake(monkeypatch, [TimeoutError("slow"), b"wrong bytes"])
    src = _source.DatasetSource("t", "https://x", "0" * 64, "t.csv")
    with pytest.raises(ValueError, match="Checksum mismatch"):
        _source.fetch(src, data_dir=str(tmp_path))
    assert not (tmp_path / "t.csv").exists()
