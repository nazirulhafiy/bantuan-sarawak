# CI

## docs check

On every pull request (open, sync, reopen, and when labels change), the **docs check** workflow compares the PR diff to a narrow watch list of design and behaviour files: `site/*.css`, `site/*.js`, and `scripts/build.py` (the builder that generates `index.html` and `about.html`). Content under `data/`, routine markdown, and generated `dist/` are not watched.

If the PR changes any watched file and changes nothing under `docs/`, the check fails. Update `docs/design.md` or another file under `docs/` in the same PR, or add the **`no-docs-needed`** label when no documentation update is required. The workflow creates that label on first run if it is missing. Use the label only when the visual or behavioural change truly needs no doc sync.

## build (test + GitHub Pages)

The **build** workflow checks the kit pin, checks generated docs, validates
published scheme source labels (`scripts/validate.py` against
`data/allowed-sources.json`), runs tests, builds `dist/`, checks analytics
dist, and uploads a Pages artifact on every push and pull request; it deploys
to GitHub Pages only on pushes to `main`.

Concurrency is split so PR runs do not stomp on each other or on production:

- **Pull requests:** concurrency group `build-pr-<number>` with `cancel-in-progress` enabled, so a new push on the same PR cancels only that PR’s older run.
- **`main`:** concurrency group `pages` with **no** cancel-in-progress, so a `main` deploy is never cancelled mid-way when another PR or push starts a build.

# Maintainer Monday (Sarawak News Cursor Project)

**Maintainer Bot** runs a modular Monday pass via the Sarawak News Cursor Project. Source re-fetch is scheduled in-repo (see §1); there is no Cursor timer for it. Only the two sections below. Each returns its own one-line result. Maintainer runs the live-site check itself (not a numbered Monday section here).

## 1. Source re-fetch

`.github/workflows/source-refetch.yml` runs on a **weekly cron** (`0 1 * * 1` — Monday 01:00 UTC / 09:00 MYT) and optionally via `workflow_dispatch`. The workflow re-fetches the official pages behind `sources/`, compares cleaned-text hashes (and transcript asset / Canva bytes for SRAS and FTES), and when something changed it opens or updates **one** GitHub issue titled exactly `source changed`, with the diff. It never commits, never fails a pull request, and never posts anywhere else.

**Monday §1 (Maintainer Bot):** read the latest scheduled `source-refetch` run’s result and any open `source changed` issue. Do **not** start the run via `workflow_dispatch` (cloud agent tokens are `actions:read` only and get 403 on dispatch).

Scripts: `scripts/check_source_changes.py` (compare + report), `scripts/snapshot_sources.py` (refresh snapshots locally when you choose to update `sources/`).

## 2. Electricity headed check

`scripts/check_electricity_headed.py` (this section). Opens the URL stored in `sources/electricity.json` in **headed** Chromium (Playwright), cleans main text the same way as `scripts/snapshot_sources.py`, normalizes with `scripts/text_normalize.py` (same rules as validate / the fact-check stack), and compares to `sources/electricity.txt`. That snapshot is now the UKAS 12 October 2026 page. The headed script itself is unchanged: it still strips a Sarawak Energy preamble and chrome, and it still exists because the old announcement returned HTTP 403 to urllib. UKAS returns HTML to urllib, so Monday §1 can re-fetch this source. Whether to retire or later repoint the headed check is a review decision, not part of this card update.

- **Difference:** open or update the single GitHub issue titled exactly `source changed`, with an `electricity (headed weekly check)` section and a short diff.
- **Load failure** (HTTP 403, timeout, Access Denied, empty body): post a clear note in that **same** issue (status + date). Never silent.
- **Match and loaded fine:** do nothing (no issue touch).
- One-line results look like `electricity headed: no change`, `electricity headed: source text differs`, or `electricity headed: load failure (…)`.

### How to run section 2 (headed dry-run)

```bash
# once per machine / fresh agent VM (idempotent)
bash scripts/ensure_playwright.sh

# mocked paths (CI / no browser)
python3 scripts/check_electricity_headed.py --dry-run --skip-issue \
  --mock-live-text /path/to/altered.txt --out /tmp/elec-changed.md
python3 scripts/check_electricity_headed.py --dry-run --skip-issue \
  --mock-failure "HTTP 403" --out /tmp/elec-fail.md

# real headed run (needs a display or xvfb-run)
xvfb-run -a python3 scripts/check_electricity_headed.py --dry-run --out /tmp/elec.md
# drop --dry-run to upsert the "source changed" issue via gh
```

# Wednesday card-audit — RETIRED

The Wednesday bantuan card-audit (the old weekly content pass that re-checked every scheme card on a schedule or timer) is **retired**. There is no Wednesday schedule, no Cursor timer, and no active card-audit automation for this. Do not reinstate one without Nazirul saying so.

Card edits still happen when needed — typically when the `source changed` issue fires, or when someone is adding, changing, or retiring a scheme. The steps below are that on-demand howto, not a weekly job.

When editing:

a) **New schemes.** Add a state scheme only when it has its own official page. The steps are under “Add a scheme”.
b) **Current schemes.** Open the official page already linked on each scheme in `data/schemes.json` and update that card so it matches the page. If the scheme is wholly past due, remove it. If an earlier phase has passed and a later phase is current, keep the card and describe the current phase. The steps are under “Change a listed scheme” and “Retire a scheme”.

If the page and the card already match, leave the card. Do not invent a figure, a date, or an eligibility line. If the page does not state it, it does not go on the card.

## Pages to re-check

Re-open the URL stored on the card. Do not replace it with a news post, an announcement index, or a different host. The Domestic Electricity Discount card is the current exception: its 2027 figures are cited from the UKAS page Nazirul named, because the old Sarawak Energy announcement is gone and no Sarawak Energy 2027 URL is invented.

### Household

- Sumbangan Keperluan Asas Sarawak (SKAS) 2026 — https://service.sarawak.gov.my/web/web/home/sla_view/0/821/
- Domestic Electricity Discount — https://ukas.sarawak.gov.my/web/subpage/news_view/50555

### Students

- Bantuan Kewangan Khas (BKK) for IPT Students, Free Laptop, and Book Voucher — https://myys.yayasansarawak.org.my/
- Inisiatif Graduan Pulang Sarawak (IGPS) and Geran Kemasukan IPT — https://yayasansarawak.org.my/en/biasiswa-2/
- Selected-Course Tuition Waiver at Four Institutions — https://meitd.sarawak.gov.my/web/subpage/webpage_view/156
- Free School Transportation Service for Students — https://yayasansarawak.org.my/en/bantuan-pelajar-ke-ipt2/

School Uniform Assistance Programme is removed from `data/schemes.json` until Free School Uniform **2027** opens on my-Yayasan (https://myys.yayasansarawak.org.my/). Do not republish the 2026 closed window. The card is not stored unpublished elsewhere in the repo — when 2027 opens, add a new `school-uniform` object to `data/schemes.json` (id `school-uniform`, group `student`, Source Yayasan Sarawak → that my-Yayasan URL), set phase/due/quotes from the live 2027 listing, and update the scheme-count tests. Maintainer Bot’s weekly Wednesday Bantuan check (10:00 MYT) runs `scripts/check_source_changes.py` against the my-Yayasan page and will flag the Free School Uniform **2027** round; treat that as the cue to restore the card.

### Housing

- HDAS Deposit Assistance — https://hdc.sarawak.gov.my/web/subpage/webpage_view/163
- SRAS Rent Assistance — https://hdc.sarawak.gov.my/web/subpage/webpage_view/139
- Rumah Spektra Permata — https://hdc.sarawak.gov.my/web/subpage/webpage_view/127
- Sri Pertiwi — https://mudenr.sarawak.gov.my/web/attachment/show/?docid=U2JnN2NtQmNWZi9DWkhaYUlUMnhsdz09OjrhxKX9m6xObBhS-XQMz_Kf

### Senior Citizen

- Senior Citizen Health Benefit (SCHB) — https://service.sarawak.gov.my/web/web/home/sla_view/0/742/
- Kenyalang Gold Card (KGC) — https://service.sarawak.gov.my/web/web/home/sla_view/211/822
- Bantuan Ihsan Kematian (BIK) — https://service.sarawak.gov.my/web/web/home/sla_view/211/847/

### New Baby

- Bantuan Ibu Bersalin (BIB) — https://kpwk.sarawak.gov.my/web/subpage/webpage_view/100 (current Source: KPWK pause notice for 10–31 December 2026; apply flow remains the Sarawak Government portal named on the card. After applications reopen on 1 January 2027, restore the Service Sarawak apply page https://service.sarawak.gov.my/web/web/home/sla_view/211/383/ as Source and drop the pause line.)
- Endowment Fund Sarawak (EFS) — https://kpwk.sarawak.gov.my/web/subpage/webpage_view/100

### Small Business

- Bantuan Ketua Isi Rumah Wanita (KIRWaS) — https://jwks.sarawak.gov.my/web/subpage/webpage_view/182
- Sarawak Micro Credit Scheme (SMCS) — https://service.sarawak.gov.my/web/web/home/sla_view/259/390
- Geran Pelancaran / Modal Mikro — https://welfare.sarawak.gov.my/web/subpage/webpage_view/159

### Welfare

- Bantuan Am (BA) and Bantuan Belia-Beliawanis (BBB) — https://welfare.sarawak.gov.my/web/subpage/webpage_view/130

Read the date lines on SKAS (the 10 November 2026 payment and the acknowledgement before mid-December 2026), the electricity discount window from January to December 2027, the Yayasan windows that close on 30 October 2026 for BKK, Free Laptop, and Book Voucher, and the BIB pause notice (10–31 December 2026 / reopen 1 January 2027 / apply by 9 December 2026) on the KPWK announcement. Also read the relative windows on IGPS, BIK, and EFS. Those are the lines that go stale first. Watch my-Yayasan for a Free School Uniform **2027** window so the school-uniform card can return.

## Change a listed scheme

Edit the object in `data/schemes.json`.

- **Amount.** Put only what that official page states into `amounts`. If the page no longer states a ringgit figure, do not keep the old one.
- **Eligibility.** Edit `paragraphs`. That array is the eligibility and description. There is no separate eligibility field.
- **Phase, due date, deadline.** Name the current phase in `paragraphs`. Put each calendar due date in `due` as well, using the page’s date phrase, so the build can wrap that same phrase in the red label. `due` is a string, or a list when the card has more than one date. The phrase must appear once in `paragraphs` or `amount_note`. The build does not append a second copy, and it does not accept HTML in the JSON. On a `copy_ordered` card the label sits inside the numbered item that already contains the phrase. If a phase has ended and a later phase is current, describe the current phase. If the scheme is wholly past due, retire it.
- **Check date.** Set `checked` in `data/site.json` to the day you re-read the pages (`YYYY-MM-DD`). That value is only the home page “Last updated” line. Do not add a “checked on” date sentence to the About page, including the about lede, `about_description`, and the figures section. Do not edit `scripts/build.py` to print the check date on About. `tests/test_build.py` expects the home “Last updated” string, including `WEDNESDAY, 14 OCT 2026` while the check date is 14 October 2026, and it expects the About page to have no “checked on” date sentence. Update the home date assertion in the same change.
- **New ringgit figure.** If the built page shows a ringgit amount the tests do not already allow, add the digits without commas to `ALLOWED_RM` in `tests/test_build.py`.

## Add a scheme

Add a scheme only when all of these are true:

- It is a Sarawak state scheme. The published directory is state only. Federal schemes stay in `docs/federal-assistance-backlog.md`.
- It has its own official `https` page. A news view, an announcement index, or a page that only mentions the scheme is not enough.
- Any amount you show is on that page, or on an official attachment that page points to.

Give it a new `id`, `level` set to `STATE`, and a `group` that already exists in `data/site.json`. A new group also needs a Phosphor duotone heading icon: add the SVG under `assets/phosphor` and map the group id in `scripts/build.py`. The tests expect 23 state schemes and 23 source links, one link on each scheme (school-uniform is out until Free School Uniform 2027). Update those counts when you add or remove a scheme or a link.

## Retire a scheme

Remove the object when the official page is gone or the scheme is closed. Do not leave its title or a stale amount in site copy. Do not put `rental`, `hdras`, or `spektra-lite` back.

## Source links

Every `links` URL must be `https`, and the host must be in `OFFICIAL_HOSTS` in `scripts/build.py`. Add a host there only when it is the agency that publishes the scheme.

Each card has exactly one `links` entry. Keep the official programme page for the agency in charge. Drop an apply portal, a duplicate “how to apply” page, or a second Yayasan page. Do not leave a card with no link.

The label is the full agency name from that page, and it must match an entry in `data/allowed-sources.json` exactly. `scripts/validate.py` (and CI) fail the build otherwise. Add a name to that allowlist before publishing a card from a new agency. **Exception:** a card whose only URL is on `service.sarawak.gov.my` is labelled **Service Sarawak**, not the ministry or department shown on the portal. Other hosts keep the full name: Housing Development Corporation, Jabatan Kebajikan Masyarakat Sarawak, Ministry of Education, Innovation and Talent Development, Yayasan Sarawak on my-Yayasan and programme pages, and so on. Drop short forms and suffixes such as “HDC”, “JKMS”, “MEITD”, “JKMS — Geran Pelancaran”, “JWKS — KIRWaS”, “Sri Pertiwi guidelines”, and “Yayasan IPT page”. Link the scheme’s own page, not the agency homepage, when the scheme has one. SRAS keeps the Housing Development Corporation page only.

The build allowlist is not the whole rule. The tests also reject these fragments on the public pages, even when the host is listed: `news_view` except the one Domestic Electricity Discount source `https://ukas.sarawak.gov.my/web/subpage/news_view/50555`, `announcement_view`, `faq_view`, `isarawakcare.sarawak.gov.my`, `Bantuan-IPT-ENG.pdf`, `article_view/0/380`, `webpage_view/117`, `sla_view/319/757`, `meitd.sarawak.gov.my/web/subpage/news_view`, `sarawakenergy.com/media-info/media-releases`, and a bare `https://hdc.sarawak.gov.my/` link. SKAS stays on `sla_view/0/821/`. BKK, Free Laptop, and Book Voucher stay on my-Yayasan, not the Yayasan IPT page.

Hosts the build already accepts:

- `ukas.sarawak.gov.my`
- `www.sarawak.gov.my`
- `service.sarawak.gov.my`
- `welfare.sarawak.gov.my`
- `www.jkm.gov.my`
- `myys.yayasansarawak.org.my`
- `yayasansarawak.org.my`
- `meitd.sarawak.gov.my`
- `hdc.sarawak.gov.my`
- `mudenr.sarawak.gov.my`
- `www.sarawakenergy.com`
- `apply-sras.ireka.my`
- `kpwk.sarawak.gov.my`
- `isarawakcare.sarawak.gov.my`
- `jwks.sarawak.gov.my`
- `mficord.sarawak.gov.my`
- `www.kpkm.gov.my`
- `app-egam.kpkm.gov.my`
- `talikhidmat.sarawak.gov.my`

## Amount basis

`amount_basis` is `page`, `attachment`, or `none`.

- `page` — the amount is on the official HTML page. `amounts` is required, and the card shows that list. Bantuan Am and Bantuan Belia-Beliawanis use `page`.
- `attachment` — the amount is only on a rate-sheet attachment, not the main HTML page. The card says “On an attachment” and still requires `amounts`. Do not use this when the figure is already on the page.
- `none` — there is no ringgit payment to show. Do not set `amounts`. Free Laptop, the school bus, and Kenyalang Gold Card use `none` with `copy_ordered`, and the numbered lines say what the person receives. Sri Pertiwi uses `none` without `copy_ordered`, so it needs `unspecified`. The build rejects `none` with amounts, and it rejects `none` when both `copy_ordered` and `unspecified` are missing.

## Numbered card bodies

A card with `"copy_ordered": true` renders `paragraphs` as a numbered list. If that card also has `amount_note`, the note is the last numbered item, not a separate paragraph. Keep `copy_ordered` on every card that already has it. Bantuan Am, Bantuan Belia-Beliawanis, and Sri Pertiwi use ordinary paragraphs.

## Do not publish rejected claims

`scripts/build.py` stops if the built pages contain any of these phrases: `wellbest`, `spta`, `siba`, `gptp`, `15 may`, `48 months`, `rm200 x` (and the × variants), `i-gps`. The tests refuse the same set.

Also leave out:

- Scheme ids `rental`, `hdras`, and `spektra-lite`.
- A SKAS amount list other than the three figures on the current card. That includes RM800. Also leave out “10 March”, “25 May”, “dedicated live page”, and “PWD”.
- “1 January 2026” and “JPN” on EFS. The application window on that card is within 1 year.
- “Use RM600”, “not the SKAS payment”, “state and federal”, “marked State”, “older rates”, and HDRAS in the about copy.

## Check the change

```bash
python3 scripts/validate.py
python3 scripts/build.py
python3 -m http.server 43123 --directory dist
python3 -m unittest discover -s tests -v
```

Open `http://127.0.0.1:43123/`. GitHub Pages publishes only after the change merges to `main`.
