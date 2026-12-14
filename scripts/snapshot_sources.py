#!/usr/bin/env python3
"""Fetch official scheme pages into sources/<id>.{txt,json}.

One snapshot per unique links[].url in data/schemes.json (18 URLs while BIB
and EFS share the KPWK pause-notice page; was 19 when BIB cited Service Sarawak).
Methods: html | pdf | transcript | manual.

Usage:
  python3 scripts/snapshot_sources.py
  python3 scripts/snapshot_sources.py --only skas,electricity
  python3 scripts/snapshot_sources.py --check   # verify existing snapshots cover all URLs
"""

from __future__ import annotations

import argparse
import email.utils
import hashlib
import json
import random
import re
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEMES_PATH = ROOT / "data" / "schemes.json"
SOURCES_DIR = ROOT / "sources"

USER_AGENT = (
    "Mozilla/5.0 (compatible; BantuanSarawakSnapshot/1.0; +https://bantuan.sarawak.news)"
)

# Network fetch policy (weekly source-refetch + local snapshot).
REQUEST_TIMEOUT_SEC = 60
MAX_FETCH_ATTEMPTS = 4
BACKOFF_BASE_SEC = 2.0
BACKOFF_CAP_SEC = 30.0
RETRY_AFTER_CAP_SEC = 60.0
# Wall-clock budget for a full re-fetch pass (workflow timeout-minutes is 90).
DEFAULT_OVERALL_DEADLINE_SEC = 75 * 60

_fetch_deadline_monotonic: float | None = None


class FetchError(Exception):
    """Raised when a URL fetch fails after retries (or hits the overall deadline)."""

    def __init__(self, message: str, *, attempts: int) -> None:
        super().__init__(message)
        self.attempts = attempts
        self.message = message

    def __str__(self) -> str:
        return f"{self.message} (after {self.attempts} attempt{'s' if self.attempts != 1 else ''})"


def set_fetch_deadline(seconds: float | None) -> None:
    """Set a monotonic overall deadline for subsequent fetch_bytes calls.

    Pass None to clear. check_source_changes sets this so the weekly job cannot
    hang even when many hosts time out through every retry.
    """
    global _fetch_deadline_monotonic
    if seconds is None:
        _fetch_deadline_monotonic = None
    else:
        _fetch_deadline_monotonic = time.monotonic() + max(0.0, seconds)


def _seconds_until_deadline() -> float | None:
    if _fetch_deadline_monotonic is None:
        return None
    return _fetch_deadline_monotonic - time.monotonic()


def _parse_retry_after(header: str | None) -> float | None:
    """Return Retry-After delay in seconds, capped; None if missing/unusable."""
    if not header:
        return None
    value = header.strip()
    if not value:
        return None
    if re.fullmatch(r"\d+", value):
        return min(float(value), RETRY_AFTER_CAP_SEC)
    try:
        when = email.utils.parsedate_to_datetime(value)
    except (TypeError, ValueError, IndexError):
        return None
    if when is None:
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    delay = (when - datetime.now(timezone.utc)).total_seconds()
    if delay <= 0:
        return 0.0
    return min(delay, RETRY_AFTER_CAP_SEC)


def _backoff_seconds(attempt_index: int, retry_after: float | None = None) -> float:
    """Exponential backoff with full jitter; honour capped Retry-After when larger."""
    exp = min(BACKOFF_CAP_SEC, BACKOFF_BASE_SEC * (2**attempt_index))
    delay = random.uniform(0.0, exp)
    if retry_after is not None:
        delay = max(delay, retry_after)
    remaining = _seconds_until_deadline()
    if remaining is not None:
        delay = min(delay, max(0.0, remaining))
    return delay


def _is_retryable_http(code: int) -> bool:
    return code == 429 or 500 <= code <= 599


def _is_retryable_os_error(exc: BaseException) -> bool:
    if isinstance(exc, TimeoutError):
        return True
    if isinstance(exc, socket.timeout):
        return True
    if isinstance(exc, ConnectionError):
        return True
    # urllib wraps many connect/timeout failures in URLError(reason=OSError/...).
    reason = getattr(exc, "reason", None)
    if isinstance(reason, (TimeoutError, socket.timeout, ConnectionError)):
        return True
    if isinstance(reason, OSError):
        # ECONNRESET, ECONNREFUSED, ETIMEDOUT, EHOSTUNREACH, etc.
        return True
    msg = str(exc).lower()
    return "timed out" in msg or "temporarily unavailable" in msg

# Stable source id per unique URL (shared pages keep one id).
URL_TO_SOURCE_ID: dict[str, str] = {
    "https://service.sarawak.gov.my/web/web/home/sla_view/0/821/": "skas",
    "https://www.sarawakenergy.com/media-info/announcements-publications/extension-of-electricity-discounts-for-sarawak-energy-account-holders-until-december-2026": "electricity",
    "https://myys.yayasansarawak.org.my/": "myys",
    "https://yayasansarawak.org.my/en/biasiswa-2/": "biasiswa",
    "https://meitd.sarawak.gov.my/web/subpage/webpage_view/156": "ftes",
    "https://yayasansarawak.org.my/en/bantuan-pelajar-ke-ipt2/": "bantuan-pelajar",
    "https://hdc.sarawak.gov.my/web/subpage/webpage_view/163": "hdas",
    "https://hdc.sarawak.gov.my/web/subpage/webpage_view/139": "sras",
    "https://hdc.sarawak.gov.my/web/subpage/webpage_view/127": "spektra-permata",
    "https://mudenr.sarawak.gov.my/web/attachment/show/?docid=U2JnN2NtQmNWZi9DWkhaYUlUMnhsdz09OjrhxKX9m6xObBhS-XQMz_Kf": "sri-pertiwi",
    "https://service.sarawak.gov.my/web/web/home/sla_view/0/742/": "schb",
    "https://service.sarawak.gov.my/web/web/home/sla_view/211/822": "kgc",
    "https://service.sarawak.gov.my/web/web/home/sla_view/211/847/": "bik",
    "https://service.sarawak.gov.my/web/web/home/sla_view/211/383/": "bib",
    "https://kpwk.sarawak.gov.my/web/subpage/webpage_view/100": "efs",
    "https://jwks.sarawak.gov.my/web/subpage/webpage_view/182": "kirwas",
    "https://service.sarawak.gov.my/web/web/home/sla_view/259/390": "smcs",
    "https://welfare.sarawak.gov.my/web/subpage/webpage_view/159": "geran-pelancaran",
    "https://welfare.sarawak.gov.my/web/subpage/webpage_view/130": "ba-bbb",
}

# Sources that must not overwrite a hand transcript / blocked fetch.
MANUAL_IDS = {"electricity"}
TRANSCRIPT_IDS = {"sras", "ftes"}

NAV_FOOTER_NOISE = re.compile(
    r"(?i)^(home|about us|services directory|payment|agency directory|"
    r"sitemap|connect with us|subscribe|copyright|disclaimer|"
    r"best viewed|visitor|hit counter|counter|login|register|"
    r"sarawakpass|english|bahasa malaysia|share this page|"
    r"is this page useful|useful\?|yes$|no$|back$|print$|"
    r"set as favourite|related services|not available|"
    r"download our mobile apps|loading\.+|ajax error|"
    r"sorry, failed to load|please contact your system|"
    r"close$|need help\?|where to get the service\?|what to bring\?)$"
)


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._chunks: list[str] = []
        self._skip = 0
        self._skip_tags = {"script", "style", "noscript", "svg", "nav", "footer", "header"}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() in self._skip_tags:
            self._skip += 1
        if tag.lower() in {"br", "p", "div", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6"}:
            self._chunks.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in self._skip_tags and self._skip:
            self._skip -= 1
        if tag.lower() in {"p", "div", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6"}:
            self._chunks.append("\n")

    def handle_data(self, data: str) -> None:
        if self._skip:
            return
        text = data.strip()
        if text:
            self._chunks.append(text + " ")

    def text(self) -> str:
        raw = "".join(self._chunks)
        lines = []
        for line in raw.splitlines():
            cleaned = re.sub(r"[ \t]+", " ", line).strip()
            if not cleaned:
                continue
            if NAV_FOOTER_NOISE.match(cleaned):
                continue
            if re.fullmatch(r"\d{1,3}(,\d{3})*", cleaned):  # lone visitor counters
                continue
            lines.append(cleaned)
        # Collapse duplicate blank-ish runs
        out: list[str] = []
        prev_blank = False
        for line in lines:
            blank = not line
            if blank and prev_blank:
                continue
            out.append(line)
            prev_blank = blank
        return "\n".join(out).strip() + "\n"


def clean_html(html: str) -> str:
    parser = _TextExtractor()
    parser.feed(html)
    parser.close()
    return parser.text()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def fetch_bytes(
    url: str,
    timeout: int = REQUEST_TIMEOUT_SEC,
    *,
    max_attempts: int = MAX_FETCH_ATTEMPTS,
) -> tuple[bytes, str]:
    """GET url with retries on timeout, connection errors, 429, and 5xx.

    Honours Retry-After when present (capped). Raises FetchError after the last
    failed attempt, or sooner if the overall fetch deadline is exhausted.
    """
    if max_attempts < 1:
        raise ValueError("max_attempts must be >= 1")

    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/pdf,*/*;q=0.8",
            "Accept-Language": "en-MY,en;q=0.9,ms;q=0.8",
        },
        method="GET",
    )

    last_exc: BaseException | None = None
    for attempt in range(1, max_attempts + 1):
        remaining = _seconds_until_deadline()
        if remaining is not None and remaining <= 0:
            raise FetchError("overall fetch deadline exhausted", attempts=attempt - 1 or 1)

        attempt_timeout = timeout
        if remaining is not None:
            # Leave a little room so we can surface the deadline cleanly.
            attempt_timeout = max(1, min(timeout, int(remaining)))

        try:
            with urllib.request.urlopen(req, timeout=attempt_timeout) as resp:
                data = resp.read()
                ctype = (
                    (resp.headers.get("Content-Type") or "")
                    .split(";")[0]
                    .strip()
                    .lower()
                )
                return data, ctype
        except urllib.error.HTTPError as exc:
            last_exc = exc
            retry_after = _parse_retry_after(exc.headers.get("Retry-After") if exc.headers else None)
            if not _is_retryable_http(exc.code) or attempt >= max_attempts:
                raise FetchError(
                    f"HTTP {exc.code}",
                    attempts=attempt,
                ) from exc
            time.sleep(_backoff_seconds(attempt - 1, retry_after))
        except urllib.error.URLError as exc:
            last_exc = exc
            if not _is_retryable_os_error(exc) or attempt >= max_attempts:
                reason = getattr(exc, "reason", exc)
                raise FetchError(f"urlopen error {reason}", attempts=attempt) from exc
            time.sleep(_backoff_seconds(attempt - 1))
        except (TimeoutError, socket.timeout, ConnectionError) as exc:
            last_exc = exc
            if attempt >= max_attempts:
                raise FetchError(str(exc) or exc.__class__.__name__, attempts=attempt) from exc
            time.sleep(_backoff_seconds(attempt - 1))

    # Unreachable, but keeps type-checkers happy.
    raise FetchError(str(last_exc) if last_exc else "fetch failed", attempts=max_attempts)


def pdf_to_text(data: bytes) -> str:
    with tempfile.NamedTemporaryFile(suffix=".pdf") as tmp:
        tmp.write(data)
        tmp.flush()
        proc = subprocess.run(
            ["pdftotext", "-layout", "-nopgbrk", tmp.name, "-"],
            check=True,
            capture_output=True,
            text=True,
        )
    text = proc.stdout
    # Light cleanup
    lines = []
    for line in text.splitlines():
        cleaned = re.sub(r"[ \t]+", " ", line).strip()
        if cleaned:
            lines.append(cleaned)
    return "\n".join(lines).strip() + "\n"


def chrome_rendered_html(url: str) -> str:
    """Load URL in headless Chrome and return document HTML (hard timeout)."""
    chrome = _find_chrome()
    with tempfile.TemporaryDirectory() as td:
        profile = Path(td) / "chrome-profile"
        profile.mkdir()
        proc = subprocess.run(
            [
                chrome,
                "--headless=new",
                "--no-sandbox",
                "--disable-gpu",
                "--disable-dev-shm-usage",
                f"--user-data-dir={profile}",
                "--virtual-time-budget=8000",
                f"--user-agent={USER_AGENT}",
                "--dump-dom",
                url,
            ],
            check=True,
            capture_output=True,
            text=True,
            timeout=45,
        )
        return proc.stdout


def _find_chrome() -> str:
    for candidate in (
        "/usr/local/bin/google-chrome",
        "/usr/bin/google-chrome",
        "/usr/bin/chromium-browser",
        "/usr/bin/chromium",
    ):
        if Path(candidate).exists():
            return candidate
    raise FileNotFoundError("chrome/chromium not found")


def load_unique_sources() -> list[tuple[str, str]]:
    schemes = json.loads(SCHEMES_PATH.read_text(encoding="utf-8"))
    seen: dict[str, str] = {}
    missing: list[str] = []
    for scheme in schemes:
        for link in scheme.get("links") or []:
            url = link["url"]
            sid = URL_TO_SOURCE_ID.get(url)
            if not sid:
                missing.append(url)
                continue
            seen.setdefault(url, sid)
    if missing:
        raise SystemExit(f"Unmapped URLs (add to URL_TO_SOURCE_ID): {missing}")
    if len(seen) != 18:
        raise SystemExit(f"Expected 18 unique URLs, got {len(seen)}")
    return sorted(((sid, url) for url, sid in seen.items()), key=lambda x: x[0])


def write_snapshot(source_id: str, url: str, text: str, method: str, extra: dict | None = None) -> None:
    SOURCES_DIR.mkdir(parents=True, exist_ok=True)
    text_path = SOURCES_DIR / f"{source_id}.txt"
    meta_path = SOURCES_DIR / f"{source_id}.json"
    normalized = text if text.endswith("\n") else text + "\n"
    text_path.write_text(normalized, encoding="utf-8")
    meta = {
        "url": url,
        "fetched": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sha256": sha256_text(normalized),
        "method": method,
    }
    if extra:
        meta.update(extra)
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"  wrote {source_id} ({method}) sha256={meta['sha256'][:12]}…")


def snapshot_one(source_id: str, url: str, *, force: bool = False) -> None:
    meta_path = SOURCES_DIR / f"{source_id}.json"
    text_path = SOURCES_DIR / f"{source_id}.txt"

    if source_id in MANUAL_IDS and not force:
        if text_path.exists() and meta_path.exists():
            print(f"  skip {source_id} (manual; keep committed transcript)")
            return
        raise SystemExit(
            f"{source_id}: method=manual needs a committed sources/{source_id}.txt "
            "(site returns 403 to automated clients)."
        )

    if source_id in TRANSCRIPT_IDS and not force:
        if text_path.exists() and meta_path.exists():
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            if meta.get("method") == "transcript":
                print(f"  skip {source_id} (transcript; keep committed transcript)")
                return

    print(f"fetch {source_id}: {url}")

    if "attachment/show" in url or url.lower().endswith(".pdf"):
        data, ctype = fetch_bytes(url)
        if "pdf" not in ctype and not data[:5].startswith(b"%PDF"):
            # Still try pdftotext
            pass
        text = pdf_to_text(data)
        write_snapshot(source_id, url, text, "pdf")
        return

    try:
        data, ctype = fetch_bytes(url)
    except FetchError as exc:
        msg = exc.message
        if msg == "HTTP 403" and source_id in MANUAL_IDS:
            raise SystemExit(f"{source_id}: 403 — use method=manual transcript") from exc
        http_match = re.fullmatch(r"HTTP (\d{3})", msg)
        if http_match and not _is_retryable_http(int(http_match.group(1))):
            # Non-retryable 4xx (other than 429): try headless Chrome for JS portals.
            print(f"  {msg}; trying headless Chrome")
            html = chrome_rendered_html(url)
            text = clean_html(html)
            write_snapshot(source_id, url, text, "html", {"via": "chrome-dump-dom"})
            return
        raise

    if "pdf" in ctype or data[:5].startswith(b"%PDF"):
        text = pdf_to_text(data)
        write_snapshot(source_id, url, text, "pdf")
        return

    html = data.decode("utf-8", errors="replace")
    text = clean_html(html)
    # Only fall back to Chrome when cleaned text is too thin (timeout hard-capped).
    if len(text) < 400:
        try:
            html = chrome_rendered_html(url)
            text = clean_html(html)
            write_snapshot(source_id, url, text, "html", {"via": "chrome-dump-dom"})
            return
        except Exception as exc:  # noqa: BLE001
            print(f"  chrome fallback failed: {exc}; keeping urllib text")
    write_snapshot(source_id, url, text, "html")


def check_coverage() -> int:
    pairs = load_unique_sources()
    missing = []
    for sid, url in pairs:
        txt = SOURCES_DIR / f"{sid}.txt"
        meta = SOURCES_DIR / f"{sid}.json"
        if not txt.exists() or not meta.exists():
            missing.append(sid)
            continue
        m = json.loads(meta.read_text(encoding="utf-8"))
        if m.get("url") != url:
            missing.append(f"{sid} url mismatch")
        if m.get("sha256") != sha256_text(txt.read_text(encoding="utf-8")):
            missing.append(f"{sid} sha256 mismatch")
        if m.get("method") not in {"html", "pdf", "transcript", "manual"}:
            missing.append(f"{sid} bad method")
    if missing:
        print("FAIL:", ", ".join(missing))
        return 1
    print(f"OK: {len(pairs)} sources")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", help="comma-separated source ids")
    parser.add_argument("--force", action="store_true", help="overwrite transcript/manual")
    parser.add_argument("--check", action="store_true", help="verify coverage only")
    args = parser.parse_args(argv)

    if args.check:
        return check_coverage()

    pairs = load_unique_sources()
    only = {x.strip() for x in args.only.split(",")} if args.only else None
    for sid, url in pairs:
        if only and sid not in only:
            continue
        snapshot_one(sid, url, force=args.force)
    return check_coverage()


if __name__ == "__main__":
    sys.exit(main())
