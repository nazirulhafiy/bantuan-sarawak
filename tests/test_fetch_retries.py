"""Mocked retry / backoff coverage for snapshot_sources.fetch_bytes."""

from __future__ import annotations

import io
import socket
import sys
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import snapshot_sources as snap  # noqa: E402


def _http_error(
    code: int,
    *,
    retry_after: str | None = None,
    url: str = "https://example.test/page",
) -> urllib.error.HTTPError:
    headers = {}
    if retry_after is not None:
        headers["Retry-After"] = retry_after
    return urllib.error.HTTPError(
        url,
        code,
        f"status {code}",
        headers,  # type: ignore[arg-type]
        io.BytesIO(b""),
    )


def _ok_response(body: bytes = b"ok", content_type: str = "text/html") -> mock.MagicMock:
    resp = mock.MagicMock()
    resp.read.return_value = body
    resp.headers = {"Content-Type": content_type}
    resp.__enter__.return_value = resp
    resp.__exit__.return_value = False
    return resp


class FetchRetryTests(unittest.TestCase):
    def setUp(self) -> None:
        snap.set_fetch_deadline(None)
        self.addCleanup(snap.set_fetch_deadline, None)

    @mock.patch("snapshot_sources.time.sleep", return_value=None)
    @mock.patch("snapshot_sources.urllib.request.urlopen")
    def test_retries_timeout_then_succeeds(
        self, urlopen: mock.MagicMock, sleep: mock.MagicMock
    ) -> None:
        urlopen.side_effect = [
            urllib.error.URLError(socket.timeout("timed out")),
            urllib.error.URLError(TimeoutError("timed out")),
            _ok_response(b"hello"),
        ]
        data, ctype = snap.fetch_bytes("https://example.test/a", max_attempts=4)
        self.assertEqual(data, b"hello")
        self.assertEqual(ctype, "text/html")
        self.assertEqual(urlopen.call_count, 3)
        self.assertEqual(sleep.call_count, 2)

    @mock.patch("snapshot_sources.time.sleep", return_value=None)
    @mock.patch("snapshot_sources.urllib.request.urlopen")
    def test_retries_429_honours_retry_after_cap(
        self, urlopen: mock.MagicMock, sleep: mock.MagicMock
    ) -> None:
        urlopen.side_effect = [
            _http_error(429, retry_after="999"),
            _ok_response(b"rate-ok"),
        ]
        data, _ctype = snap.fetch_bytes("https://example.test/b", max_attempts=3)
        self.assertEqual(data, b"rate-ok")
        self.assertEqual(sleep.call_count, 1)
        waited = sleep.call_args.args[0]
        # 999s Retry-After is capped; backoff jitter cannot reduce below that cap.
        self.assertEqual(waited, snap.RETRY_AFTER_CAP_SEC)

    @mock.patch("snapshot_sources.time.sleep", return_value=None)
    @mock.patch("snapshot_sources.urllib.request.urlopen")
    def test_retries_5xx_then_gives_up_with_attempt_count(
        self, urlopen: mock.MagicMock, sleep: mock.MagicMock
    ) -> None:
        urlopen.side_effect = [_http_error(503)] * 4
        with self.assertRaises(snap.FetchError) as ctx:
            snap.fetch_bytes("https://example.test/c", max_attempts=4)
        self.assertEqual(ctx.exception.attempts, 4)
        self.assertIn("after 4 attempts", str(ctx.exception))
        self.assertIn("HTTP 503", str(ctx.exception))
        self.assertEqual(urlopen.call_count, 4)
        self.assertEqual(sleep.call_count, 3)

    @mock.patch("snapshot_sources.time.sleep", return_value=None)
    @mock.patch("snapshot_sources.urllib.request.urlopen")
    def test_does_not_retry_http_404(
        self, urlopen: mock.MagicMock, sleep: mock.MagicMock
    ) -> None:
        urlopen.side_effect = _http_error(404)
        with self.assertRaises(snap.FetchError) as ctx:
            snap.fetch_bytes("https://example.test/missing", max_attempts=4)
        self.assertEqual(ctx.exception.attempts, 1)
        self.assertIn("HTTP 404", str(ctx.exception))
        self.assertEqual(urlopen.call_count, 1)
        sleep.assert_not_called()

    @mock.patch("snapshot_sources.time.sleep", return_value=None)
    @mock.patch("snapshot_sources.urllib.request.urlopen")
    def test_overall_deadline_stops_retries(
        self, urlopen: mock.MagicMock, sleep: mock.MagicMock
    ) -> None:
        urlopen.side_effect = urllib.error.URLError(socket.timeout("timed out"))
        snap.set_fetch_deadline(0.0)  # already expired
        with self.assertRaises(snap.FetchError) as ctx:
            snap.fetch_bytes("https://example.test/deadline", max_attempts=4)
        self.assertIn("overall fetch deadline exhausted", str(ctx.exception))
        urlopen.assert_not_called()
        sleep.assert_not_called()

    def test_parse_retry_after_seconds_and_http_date(self) -> None:
        self.assertEqual(snap._parse_retry_after("12"), 12.0)
        self.assertEqual(snap._parse_retry_after("90"), snap.RETRY_AFTER_CAP_SEC)
        self.assertIsNone(snap._parse_retry_after(None))
        self.assertIsNone(snap._parse_retry_after("not-a-date"))


class CheckSourceFetchOkTests(unittest.TestCase):
    def setUp(self) -> None:
        snap.set_fetch_deadline(None)
        self.addCleanup(snap.set_fetch_deadline, None)

    @mock.patch("snapshot_sources.fetch_bytes")
    def test_fetch_ok_includes_attempt_count(self, fetch_bytes: mock.MagicMock) -> None:
        import check_source_changes as csc

        fetch_bytes.side_effect = snap.FetchError(
            "urlopen error timed out", attempts=4
        )
        data, err = csc.fetch_ok("https://example.test/x")
        self.assertIsNone(data)
        self.assertIsNotNone(err)
        assert err is not None
        self.assertIn("after 4 attempts", err)


if __name__ == "__main__":
    unittest.main()
