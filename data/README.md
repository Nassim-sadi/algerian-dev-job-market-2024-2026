# Data Dictionary

## Primary files

| File | Rows | Description | PII |
|------|------|-------------|-----|
| `telegram_jobs.csv` | 1,191 | Deduped Telegram Tech Jobs Occean. Primary for metrics. Columns: `date,year,company,job_title,city,remote,contract_type,experience,seniority,technologies` | No (apply_url is public post link only) |
| `telegram_jobs_raw.csv` | 1,283 | Before dedup (92 dup removed via md5). Not committed if ignored. | - |
| `jobs_all.csv` | 386 | Raw web (Trustme 115 + LinkedIn 150 + Emploitic 54 + misc). Before `is_dev_job` filter. | No |
| `jobs_clean.csv` | 319 | After dev-filter + `TECH_ALIASES` normalization. Columns: `url,title,company,level_norm,location,remote,source,techs_raw,techs_norm` | No |
| `exports/metrics_for_graphs.xlsx` | 21 sheets | Graph-ready tidy tables (counts + pct). | No |
| `exports/csv/*.csv` | 20 CSVs | Same as Excel sheets | No |

## Field definitions

* `seniority` / `level_norm`: heuristic from title (`junior|mid|senior|lead|intern|unknown|expert`). 76% unknown in Telegram — normal, many posts omit level.
* `technologies` / `techs_norm`: comma/pipe-separated normalized tech tags (word-boundary match). See `config.py:TECH_PATTERNS` and `clean_and_analyze.py:TECH_ALIASES`.
* `city`: normalized via `CITY_MAP` (`parse_telegram.py:354-540`). Alger includes all suburbs (Hydra, Bab Ezzouar, etc.).
* `remote`: `Remote|Hybrid|On-site|Unknown`.
* `contract_type`: Telegram only reliably has `Unknown 98%`; Trustme has `CDI/CDD`.

## Excluded (never commit)

`data/*contacts*.csv/xlsx`, `data/junior_companies*`, `messages.html`, `data/raw/` — contain contact PII or raw HTML. `.gitignore`d.
