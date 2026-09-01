# Metrics v2 — Smart Fixes (Changelog)

**Problem (v1 dumped, not smart):**

1. **Git as #1** — `01_tech_freq_tele: Git 393 (33%)` topped the ranking in `metrics_for_graphs.xlsx`. Git co-occurs with every framework (React+Git, Python+Git), so counting it as a stack inflated the chart and hid real framework demand.
2. **Location split** — `04b_location_web` had Alger fragmented: `Alger (96)` + `Algiers, Algiers, Algeria (72)` + `Algiers, Algeria (15)` + `Algeria (18)` = 4 rows for the capital (total 201 vs real 232). Same for `Bab Ezzouar, Algiers` etc. Counts were dumped (`value_counts` on raw strings).

**Fix (v2 in `metrics_for_graphs_v2.xlsx`):**

* **Tech taxonomy split** — 3 sheets per source (see entropy):
  * `01_tele_stacks` / `01b_web_stacks` — **Stacks only** (frameworks/languages/ERP/mobile). Excluded `STACK_EXCLUDE = {Git, GitHub, GitLab, Jira, Confluence, Agile, Scrum, HTML/CSS, REST API, CI/CD, SQL, Figma...}` — now top is `React 359 (30.1%)`, `JavaScript 292`, `Python 271`, `Node.js 228`, `PHP 171` — sensible.
  * `01_tele_infra` / `01b_web_infra` — Infra/DB (`Docker, Kubernetes, PostgreSQL, MySQL...`)
  * `01_tele_tools` / `01b_web_tools` — Tools/methodologies (`Git 393`, `CI/CD 114` etc.) for reference, not main chart.
* **Location normalized** — Reused `parse_telegram.py:CITY_MAP:354-540` + `normalize_city:543-571` on `jobs_clean.csv:location`. New `04b_loc_web_norm` collapses to `Alger 232 (72.7%)`, `Oran 9`, vs old `04b_loc_web_raw` with 34 variants. Telegram already normalized (Alger 927/77.8%).

**For graphs:**
* Use `01_*_stacks` for "Most demanded frameworks" bar.
* Use `04b_loc_web_norm` (not raw) for geo bar.
* `00_overview_diff` sheet summarizes diff.

**v3 Clarification (Telegram-primary):** Telegram (1,191) is the repost hub — it reposts web (Trustme/Emploitic/LinkedIn) + direct. Overlap: exact `title|company` 23/319 (7.2%), title overlap 51, company overlap 38 (Yassir, AYRADE, Icosnet...). **Do not sum to 1,510. Focus graphs on `*_tele` sheets (n=1,191); `*_web` is validation only.** README now reflects Telegram as primary (v0.3.0).

**Files:** `data/exports/metrics_for_graphs.xlsx` kept as v1 archive; `metrics_for_graphs_v2.xlsx` is the smart version (v2 + Telegram-primary). CSVs in `csv_v2/`.

**Note:** JavaScript remains high (24.5%) — it's a language, not a tool, but if you want frameworks only, filter JS/TS out in your chart (already easy from stacks sheet).
