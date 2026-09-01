# Algerian Developer Job Market — 2024-2026

> **Neutral, descriptive analysis of 1,191 developer jobs** (Telegram Tech Jobs Occean 🇩🇿, primary) • No stack advice — just metrics.

**Coverage:** Apr 2024 – Aug 2026 | 621+ companies | **Primary source: Telegram (1,191 deduped)** — Web (Trustme/Emploitic/LinkedIn, 319) is overlapping and shown only for validation (Telegram reposts web). Do not sum to 1,510.

**Graph-ready exports (v2 smart is primary — Telegram-focused):** [`data/exports/metrics_for_graphs_v2.xlsx`](data/exports/metrics_for_graphs_v2.xlsx) (24 sheets — stacks/infra/tools split, locations normalized, Telegram primary) + [`data/exports/csv_v2/`](data/exports/csv_v2/) — v1 kept as archive. Details: [`docs/metrics_v2.md`](docs/metrics_v2.md)

---

## TL;DR Metrics

| Metric | Value |
|--------|-------|
| **Total jobs (primary, deduped)** | **1,191 Telegram** ( Apr 2024 → Aug 2026). Web 319 is overlapping subset — not summed. See Sources. |
| **Top technologies (Telegram, n=1,191, v2 stacks only)** | React 30.1% (359), JavaScript 24.5%, Python 22.8%, Node.js 19.1%, PHP 14.4% (`Git 33%` moved to `01_tele_tools`) |
| **Seniority (Telegram, primary)** | unknown 76.0% (905), senior 13.9% (166), **junior 4.2% (50)**, lead 2.3%, mid 2.1%, intern 1.5% |
| **Seniority (Web, for validation only)** | senior 63.9% (204), mid 19.7% (63), junior 11.3% (36) — web is senior-heavy, likely reposted to Telegram |
| **Top cities (Telegram)** | Alger 77.8% (927), Constantine 1.5%, Oran 1.4%, Sétif 1.2%, Blida 1.2% |
| **Remote (Telegram)** | On-site 50.6%, Remote 20.5%, Hybrid 19.1% |
| **Years (Telegram)** | 2024: 212, 2025: 684, 2026: 295 (partial) |

> **Limitation:** 76% `unknown` seniority — labels come from title heuristics (`parse_telegram.py`, `clean_and_analyze.py`). Junior count is *labeled* junior only.

---

## Sources & Methodology

| Source | URL | Method | Period | Raw | Used | Role |
|--------|-----|--------|--------|-----|------|------|
| **Telegram — Tech Jobs Occean 🇩🇿 (primary)** | `t.me` export `messages.html` + `messages2.html` | Local `BeautifulSoup` parse (`parse_telegram.py:575-585`) | 2024-04-21 → 2026-08-26 | 1,283 | **1,191** deduped | **Primary — all metrics, graphs, seniority/city are from this** |
| Trustme.work | `https://www.trustme.work/` | `__NEXT_DATA__` JSON (`scraper_all.py:105-206`) | 2024-08 → 2026-08 | 115* | 115 | Validation — overlaps Telegram (exact title|company 7.2% of web, company overlap 38) — not summed |
| Emploitic.com | `https://emploitic.com/offres-d-emploi/q-{query}` | Paginated HTML scrape (`scraper.py:114-163`, `REQUEST_DELAY=2s`) | 2024-08 → 2026-08 | 54* | 54 | Validation — reposted to Telegram |
| LinkedIn | `linkedin.com/jobs-guest/...` (guest API) | Public HTML (no login) (`scraper_all.py:341-542`) | — | 150* | 150 (in web) | Validation only — higher ToS risk, see Legal |

*Web 319 = trustme 115 + emploitic 54 + linkedin 150. Telegram likely reposts web + direct: exact `title|company` overlap 23/319 (7.2%), title overlap 51, company overlap 38 (e.g., Yassir, AYRADE, Icosnet). **Do not sum 1,191 + 319 = 1,510.**

**Dedup:** `fingerprint(title,company)` MD5 within each source. Cross-source not deduped — hence focus on Telegram. **Tech detection:** word-boundary regex (`config.py:57-89` + `TECH_ALIASES` `clean_and_analyze.py:174-295`). **Level:** heuristic senior > mid > junior. **City:** `CITY_MAP` normalization (`parse_telegram.py:354-540`), v2 applies to web too.

Reproduce: `pip install -r requirements.txt && python parse_telegram.py` (requires `TELEGRAM_EXPORT_DIR`) and `python clean_and_analyze.py`. See `data/README.md` for columns.

---

## What’s in `data/exports/metrics_for_graphs_v2.xlsx` (v2 — smart, use this)

Tidy tables — one row = one category, ready for pivot/charts. Also as CSVs in `data/exports/csv_v2/`. v1 kept as archive `metrics_for_graphs.xlsx`.

| Sheet | Content | Use |
|-------|---------|-----|
| `00_overview_diff` | v1 → v2 fixes (Git split, location normalized) | Changelog |
| `01_tele_stacks` / `01b_web_stacks` | **Stacks only** × count × pct (Top 30, no Git/tools) | Bar chart — **use this** |
| `01_tele_infra` / `01b_web_infra` | Infra/DB (Docker, PostgreSQL…) | Separate bar |
| `01_tele_tools` / `01b_web_tools` | Tools (Git, Jira, Agile…) | Reference only |
| `02_seniority_tele` / `02b_seniority_web` | Seniority distribution | Pie |
| `03_seniority_x_stack_tele` | Stack × junior/mid/senior/unknown + `junior_pct` | Stacked bar |
| `04_location_tele` | City × count (already normalized) | Map / bar |
| `04b_loc_web_norm` | **Web normalized** (Alger 232/72.7% collapsed via `CITY_MAP`) | Map — **use this, not raw** |
| `04b_loc_web_raw` | Web raw (for audit, 34 variants) | Audit only |
| `05_remote_tele` | Remote/Hybrid/On-site | Donut |
| `06_companies_tele` | Top 20 companies by post count | Bar (no PII) |
| `07_contract_tele` | Contract type (CDI etc.) | Bar — note 98% Unknown in Telegram |
| `08_year_tele` / `08_year_x_stack_tele` | Year × count, stack × year pivot | Trend line |

No contacts/PII in exports. Full anonymized tables are in `data/telegram_jobs.csv` and `data/jobs_clean.csv`. See [`docs/metrics_v2.md`](docs/metrics_v2.md) for fix details.

---

## Repo Structure

```
.
├── parse_telegram.py       # Telegram HTML → telegram_jobs.csv
├── scraper.py / scraper_all.py  # Emploitic + Trustme + LinkedIn
├── clean_and_analyze.py    # Filter + normalize → jobs_clean.csv + stats
├── build_metrics_export.py # Generates metrics_for_graphs.xlsx
├── config.py               # TECH_PATTERNS, LOCATION, REQUEST_DELAY
├── data/
│   ├── telegram_jobs.csv       # 1,191 deduped (primary)
│   ├── jobs_clean.csv          # 319 dev-filtered web
│   ├── jobs_all.csv            # 386 raw web
│   └── exports/
│       ├── metrics_for_graphs_v2.xlsx  # v2 smart (primary)
│       ├── metrics_for_graphs.xlsx     # v1 archive (dumped)
│       └── csv_v2/             # v2 sheets as CSV
├── FINAL_REPORT.md         # Previous detailed report (archived)
└── requirements.txt
```

---

## Legal & Ethics

* Public job posts only, no login bypass, `REQUEST_DELAY=2s` + UA rotation. Respects rate limits.
* **LinkedIn guest API** carries higher ToS risk (frequent `999` blocks). Included for completeness — use at own risk or omit with `scraper_all.py --no-linkedin`.
* **Telegram:** Aggregated counts only; `data/*contacts*.csv/xlsx` and raw `messages.html` are `.gitignore`d and **never published** (PII).
* **Copyright:** Facts (title, company, tech tags) are not copyrighted; full descriptions are not republished.
* **License:** Code `MIT` (`LICENSE`), aggregated data `CC BY 4.0` (`DATA_LICENSE` — cite source). If owner requests takedown, open an issue.
* This is non-commercial research. List sources when reusing charts.

---

## Citation

```
Algerian Developer Job Market 2024-2026 (1,191 jobs, Telegram primary, v2 smart)
Primary: Telegram Tech Jobs Occean (1,191). Web (Trustme/Emploitic/LinkedIn) is overlapping validation.
https://github.com/Nassim-sadi/algerian-dev-job-market-2024-2026 (v2: metrics_for_graphs_v2.xlsx)
```

Cite **Telegram 1,191** as N (not 1,510). Pin release `v0.3.0` (Telegram-primary) for academic use.

---

## How to Run

```bash
pip install -r requirements.txt
# Telegram: place messages.html + messages2.html in data/raw/ or set TELEGRAM_EXPORT_DIR
python parse_telegram.py
python clean_and_analyze.py
python build_metrics_export_v2.py  # -> data/exports/metrics_for_graphs_v2.xlsx (smart)
# v1: python build_metrics_export.py -> metrics_for_graphs.xlsx (archived)
```

PRs welcome — especially fixes to `extract_level` heuristics and `TECH_ALIASES`.
