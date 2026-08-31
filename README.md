# Algerian Developer Job Market — 2024-2026

> **Neutral, descriptive analysis of 1,510 developer jobs** (1,191 Telegram + 319 web) • No stack advice — just metrics.

**Coverage:** Apr 2024 – Aug 2026 | 621+ companies | Sources: Telegram (Tech Jobs Occean 🇩🇿) + Trustme.work + Emploitic.com
**Graph-ready exports:** [`data/exports/metrics_for_graphs.xlsx`](data/exports/metrics_for_graphs.xlsx) (21 sheets) + [`data/exports/csv/`](data/exports/csv/)

---

## TL;DR Metrics

| Metric | Value |
|--------|-------|
| **Total jobs (deduped)** | **1,510** = 1,191 Telegram + 319 web (dev-filtered) |
| **Top technologies (Telegram, n=1,191)** | Git 33.0% (393), React 30.1% (359), JavaScript 24.5%, Python 22.8%, PostgreSQL 19.9% |
| **Seniority (Telegram)** | unknown 76.0% (905), senior 13.9% (166), **junior 4.2% (50)**, lead 2.3%, mid 2.1%, intern 1.5% |
| **Seniority (Web, n=319)** | senior 63.9% (204), mid 19.7% (63), junior 11.3% (36) — web is senior-heavy |
| **Top cities (Telegram)** | Alger 77.8% (927), Constantine 1.5%, Oran 1.4%, Sétif 1.2%, Blida 1.2% |
| **Remote (Telegram)** | On-site 50.6%, Remote 20.5%, Hybrid 19.1% |
| **Years** | 2024: 212, 2025: 684, 2026: 295 (partial) |

> **Limitation:** 76% `unknown` seniority — labels come from title heuristics (`parse_telegram.py`, `clean_and_analyze.py`). Junior count is *labeled* junior only.

---

## Sources & Methodology

| Source | URL | Method | Period | Raw | Used | Notes |
|--------|-----|--------|--------|-----|------|-------|
| Telegram — Tech Jobs Occean 🇩🇿 | `t.me` export `messages.html` + `messages2.html` | Local `BeautifulSoup` parse (`parse_telegram.py:575-585`) | 2024-04-21 → 2026-08-26 | 1,283 | **1,191** deduped | Fingerprint `company\|title\|techs` (md5), 92 dup removed |
| Trustme.work | `https://www.trustme.work/` | `__NEXT_DATA__` JSON (`scraper_all.py:105-206`) | 2024-08 → 2026-08 | 115* | 115 | Filtered via `is_dev_job` (`clean_and_analyze.py:125-148`) |
| Emploitic.com | `https://emploitic.com/offres-d-emploi/q-{query}` | Paginated HTML scrape (`scraper.py:114-163`, `REQUEST_DELAY=2s`) | 2024-08 → 2026-08 | 54* | 54 | 33 search terms (`config.py:52-55`) |
| LinkedIn | `linkedin.com/jobs-guest/...` (guest API) | Public HTML (no login) (`scraper_all.py:341-542`) | — | 150* | 150 (in web) | *Included in `jobs_all.csv:386` → `jobs_clean.csv:319` after filter; higher ToS risk — see Legal* |

*Web breakdown from `jobs_clean.csv:319` = linkedin 150 + trustme 115 + emploitic 54.*

**Dedup:** `fingerprint(title,company)` MD5 across sources. **Tech detection:** word-boundary regex (`config.py:57-89` + `TECH_ALIASES` `clean_and_analyze.py:174-295`). **Level:** heuristic senior > mid > junior. **City:** `CITY_MAP` normalization (`parse_telegram.py:354-540`).

Reproduce: `pip install -r requirements.txt && python parse_telegram.py` (requires `TELEGRAM_EXPORT_DIR`) and `python clean_and_analyze.py`. See `data/README.md` for columns.

---

## What’s in `data/exports/metrics_for_graphs.xlsx`

Tidy tables — one row = one category, ready for pivot/charts. Also as CSVs in `data/exports/csv/`.

| Sheet | Content | Use |
|-------|---------|-----|
| `00_overview` | N raw/deduped/filtered | Coverage slide |
| `01_tech_freq_tele` / `01b_tech_freq_web` | Technology × count × pct (Top 30) | Bar chart |
| `02_seniority_tele` / `02b_seniority_web` | Seniority distribution | Pie |
| `03_seniority_x_tech_tele` | Tech × junior/mid/senior/unknown + `junior_pct` | Stacked bar |
| `04_location_tele` | City × count | Map / bar |
| `05_remote_tele` | Remote/Hybrid/On-site | Donut |
| `06_companies_tele` | Top 20 companies by post count | Bar (no PII) |
| `07_contract_tele` | Contract type (CDI etc.) | Bar — note 98% Unknown in Telegram |
| `08_year_tele` / `08c_year_x_tech_tele` | Year × count, tech × year pivot | Trend line |
| `09_sample_*` | 100-row anonymized sample | Example / validation |

No contacts/PII in exports. Full anonymized tables are in `data/telegram_jobs.csv` and `data/jobs_clean.csv`.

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
│   └── exports/metrics_for_graphs.xlsx  # Graph-ready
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
Algerian Developer Job Market 2024-2026 (1,510 jobs)
Sources: Telegram Tech Jobs Occean, Trustme.work, Emploitic.com
https://github.com/YOUR_USER/algerian-dev-job-market-2024-2026
```

Set `YOUR_USER` after creating the GitHub repo. For academic use, pin the release tag (e.g., `v0.1.0`).

---

## How to Run

```bash
pip install -r requirements.txt
# Telegram: place messages.html + messages2.html in data/raw/ or set TELEGRAM_EXPORT_DIR
python parse_telegram.py
python clean_and_analyze.py
python build_metrics_export.py  # -> data/exports/metrics_for_graphs.xlsx
```

PRs welcome — especially fixes to `extract_level` heuristics and `TECH_ALIASES`.
