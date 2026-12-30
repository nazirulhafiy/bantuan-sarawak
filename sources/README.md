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
- `electricity` — UKAS news page fetched as HTML (`method: html`). The previous Sarawak Energy announcement used `method: manual` because that host returned HTTP 403.

Shared URLs (several cards, one snapshot): `myys` (BKK, laptop, book voucher), `biasiswa`, `bantuan-pelajar` (school transport), `ba-bbb`.

Change detection (no commits) is `scripts/check_source_changes.py`, run by `.github/workflows/source-refetch.yml` on a weekly Monday cron (`0 1 * * 1` UTC) and optionally via `workflow_dispatch`. Maintainer Monday section 1 reads the latest scheduled run and any `source changed` issue — it does not dispatch the workflow. The workflow opens or updates one issue titled `source changed` when hashes or transcript asset bytes differ.
