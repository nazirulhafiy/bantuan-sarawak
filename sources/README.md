# Official source snapshots

One cleaned snapshot per unique scheme `links[].url` in `data/schemes.json` (18 URLs while BIB and EFS share the KPWK page for the BIB pause notice).

| File | Method |
| --- | --- |
| `*.txt` | Cleaned main text used for fact-checking |
| `*.json` | `{url, fetched, sha256, method}` where `method` is `html`, `pdf`, `transcript`, or `manual` |

Refresh:

```bash
python3 scripts/snapshot_sources.py
```

Special cases:

- `sras` — HDC Canva embed (`method: transcript`)
- `ftes` — MEITD FAQ images (`method: transcript`)
- `electricity` — Sarawak Energy returns HTTP 403 to automated clients (`method: manual`)

Shared URLs (several cards, one snapshot): `myys`, `biasiswa`, `bantuan-pelajar`, `ba-bbb`.

Change detection (no commits) is `scripts/check_source_changes.py`, run by `.github/workflows/source-refetch.yml` on a weekly Tuesday cron (`0 13 * * 2` — 13:00 UTC / 21:00 MYT) and optionally via `workflow_dispatch`. Maintainer weekly check (Wednesday 10:00 AM MYT) section 1 reads the newest scheduled run from the last 72 hours and any `source changed` issue — it does not dispatch the workflow. The workflow opens or updates one issue titled `source changed` when hashes or transcript asset bytes differ.

Fetches use a 60s per-request timeout, up to 4 attempts with exponential backoff + jitter on timeouts / connection errors / HTTP 429 and 5xx (`Retry-After` honoured, capped), plus an overall ~75 minute deadline for the compare pass. The workflow job itself is capped at `timeout-minutes: 90`. Failures after retries still appear in the issue body with the attempt count; nothing is committed and the job still exits green.
