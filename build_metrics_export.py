"""
Build neutral metrics export for graphing.
Creates: data/exports/metrics_for_graphs.xlsx (10 sheets) + data/exports/csv/*.csv
Uses: telegram_jobs.csv (primary, 1191) + jobs_clean.csv (web aggregated 319)
No PII, no advice. Just counts.
"""
import os, csv, re
import pandas as pd
from collections import Counter
from pathlib import Path

BASE = Path(__file__).resolve().parent
TELE = BASE / "data/telegram_jobs.csv"
CLEAN = BASE / "data/jobs_clean.csv"
OUT_DIR = BASE / "data/exports"
CSV_DIR = OUT_DIR / "csv"
OUT_XLSX = OUT_DIR / "metrics_for_graphs.xlsx"

OUT_DIR.mkdir(parents=True, exist_ok=True)
CSV_DIR.mkdir(parents=True, exist_ok=True)

# Load
df_tele = pd.read_csv(TELE, encoding="utf-8")
df_clean = pd.read_csv(CLEAN, encoding="utf-8")

# Helpers
def pct(s, total): return round(s/total*100, 2) if total else 0

# 1. Overview
total_tele = len(df_tele)
total_clean = len(df_clean)
# telegram raw vs deduped: raw file exists?
raw_path = BASE / "data/telegram_jobs_raw.csv"
total_raw = None
if raw_path.exists():
    try:
        total_raw = sum(1 for _ in open(raw_path, encoding="utf-8")) -1
    except: total_raw = None

overview = [
    {"dataset": "Telegram (Tech Jobs Occean) - raw extracted", "count": total_raw if total_raw else "n/a", "period": "2024-04-21 to 2026-08-26", "source": "Telegram Desktop export messages.html + messages2.html", "notes": "Before dedup (fingerprint company|title|techs)"},
    {"dataset": "Telegram - deduped (used for metrics)", "count": total_tele, "period": "2024-04-21 to 2026-08-26", "source": "Telegram", "notes": "1191 after dedup; 1283 raw => 92 dup removed"},
    {"dataset": "Web - jobs_all.csv (Trustme + Emploitic + LinkedIn)", "count": 386, "period": "2024-08 to 2026-08", "source": "Trustme.work + Emploitic.com + LinkedIn guest", "notes": "386 raw"},
    {"dataset": "Web - jobs_clean.csv (dev-filtered)", "count": total_clean, "period": "2024-08 to 2026-08", "source": "Web filtered", "notes": "319 after is_dev_job filter"},
    {"dataset": "TOTAL (Telegram + Web clean)", "count": total_tele + total_clean, "period": "2024-04 to 2026-08", "source": "All", "notes": "For combined charts use separately; years only reliable for Telegram + Trustme"},
]
df_overview = pd.DataFrame(overview)

# 2. Tech frequency - Telegram
tech_counter_tele = Counter()
for t in df_tele["technologies"].dropna():
    for x in str(t).split(","):
        x=x.strip()
        if x: tech_counter_tele[x]+=1
tech_freq_tele = pd.DataFrame([{"technology": k, "count": v, "pct_of_1191": round(v/total_tele*100,2)} for k,v in tech_counter_tele.most_common(30)])

# Tech frequency - Web clean (techs_norm pipe)
tech_counter_clean = Counter()
for t in df_clean["techs_norm"].dropna():
    for x in str(t).split("|"):
        x=x.strip()
        if x: tech_counter_clean[x]+=1
tech_freq_clean = pd.DataFrame([{"technology": k, "count": v, "pct_of_319": round(v/total_clean*100,2)} for k,v in tech_counter_clean.most_common(30)])

# Combined for reference (telegram + clean)
combined_counter = tech_counter_tele + tech_counter_clean
# but note different taxonomies; keep separate

# 3. Seniority overall
def seniority_table(df, col):
    vc = df[col].value_counts(dropna=False)
    total = len(df)
    rows=[]
    for lvl in ["junior","mid","senior","lead","intern","unknown","expert"]:
        if lvl in vc:
            c = int(vc[lvl])
            rows.append({"seniority": lvl, "count": c, "pct": round(c/total*100,2)})
    # add any remaining
    for lvl,c in vc.items():
        if str(lvl) not in [r["seniority"] for r in rows]:
            rows.append({"seniority": str(lvl), "count": int(c), "pct": round(int(c)/total*100,2)})
    # sort by count desc
    rows = sorted(rows, key=lambda x: -x["count"])
    return pd.DataFrame(rows)

df_senior_tele = seniority_table(df_tele, "seniority")
df_senior_clean = seniority_table(df_clean, "level_norm")

# 4. Seniority x Tech matrix (neutral)
# Telegram
key_techs_tele = [t for t,_ in tech_counter_tele.most_common(15)]
rows=[]
for tech in key_techs_tele:
    mask = df_tele["technologies"].fillna("").apply(lambda s: tech in [x.strip() for x in str(s).split(",")])
    sub = df_tele[mask]
    total = len(sub)
    if total==0: continue
    vc = sub["seniority"].value_counts()
    rows.append({
        "technology": tech,
        "total_jobs": total,
        "junior": int(vc.get("junior",0)),
        "mid": int(vc.get("mid",0)),
        "senior": int(vc.get("senior",0)),
        "lead": int(vc.get("lead",0)),
        "intern": int(vc.get("intern",0)),
        "unknown": int(vc.get("unknown",0)),
        "junior_pct": round(int(vc.get("junior",0))/total*100,2),
        "senior_pct": round(int(vc.get("senior",0))/total*100,2),
        "unknown_pct": round(int(vc.get("unknown",0))/total*100,2),
    })
df_senior_tech_tele = pd.DataFrame(rows).sort_values("total_jobs", ascending=False)

# Web clean matrix
key_techs_clean = [t for t,_ in tech_counter_clean.most_common(15)]
rows2=[]
for tech in key_techs_clean:
    mask = df_clean["techs_norm"].fillna("").apply(lambda s: tech in [x.strip() for x in str(s).split("|")])
    sub = df_clean[mask]
    total = len(sub)
    if total==0: continue
    vc = sub["level_norm"].value_counts()
    rows2.append({
        "technology": tech,
        "total_jobs": total,
        "junior": int(vc.get("junior",0)),
        "mid": int(vc.get("mid",0)),
        "senior": int(vc.get("senior",0)),
        "expert": int(vc.get("expert",0)),
        "unknown": int(vc.get("unknown",0)),
        "junior_pct": round(int(vc.get("junior",0))/total*100,2) if total else 0,
    })
df_senior_tech_clean = pd.DataFrame(rows2).sort_values("total_jobs", ascending=False)

# 5. Location
loc_tele = df_tele["city"].value_counts().reset_index()
loc_tele.columns = ["city","count"]
loc_tele["pct"] = (loc_tele["count"]/total_tele*100).round(2)

loc_clean = df_clean["location"].fillna("Non-spécifié").replace("", "Non-spécifié").value_counts().reset_index()
loc_clean.columns = ["location","count"]
loc_clean["pct"] = (loc_clean["count"]/total_clean*100).round(2)

# 6. Remote
rem_tele = df_tele["remote"].value_counts().reset_index()
rem_tele.columns = ["remote","count"]
rem_tele["pct"] = (rem_tele["count"]/total_tele*100).round(2)

rem_clean = df_clean["remote"].fillna("non-spécifié").replace("", "non-spécifié").value_counts().reset_index()
rem_clean.columns = ["remote","count"]
rem_clean["pct"] = (rem_clean["count"]/total_clean*100).round(2)

# 7. Companies top 20
comp_tele = df_tele["company"].value_counts().head(20).reset_index()
comp_tele.columns = ["company","count"]
comp_tele["pct"] = (comp_tele["count"]/total_tele*100).round(2)

comp_clean = df_clean["company"].fillna("Unknown").replace("", "Unknown").value_counts().head(20).reset_index()
comp_clean.columns = ["company","count"]
comp_clean["pct"] = (comp_clean["count"]/total_clean*100).round(2)

# 8 Contract type
contract_tele = df_tele["contract_type"].value_counts().reset_index()
contract_tele.columns = ["contract_type","count"]
contract_tele["pct"] = (contract_tele["count"]/total_tele*100).round(2)

contract_clean = df_clean["contract"].fillna("Unknown").replace("", "Unknown").value_counts().reset_index()
contract_clean.columns = ["contract","count"]
contract_clean["pct"] = (contract_clean["count"]/total_clean*100).round(2)

# 9 Year trend
df_tele["year"] = pd.to_datetime(df_tele["date"], errors="coerce").dt.year
year_tele = df_tele["year"].value_counts().sort_index().reset_index()
year_tele.columns = ["year","count"]
year_tele["pct"] = (year_tele["count"]/total_tele*100).round(2)

# Year x tech for telegram (top 8 techs)
top8 = [t for t,_ in tech_counter_tele.most_common(8)]
year_tech_rows=[]
for tech in top8:
    for year in sorted(df_tele["year"].dropna().unique()):
        c = ((df_tele["year"]==year) & df_tele["technologies"].fillna("").apply(lambda s: tech in [x.strip() for x in str(s).split(",")])).sum()
        year_tech_rows.append({"technology": tech, "year": int(year), "count": int(c)})
df_year_tech = pd.DataFrame(year_tech_rows).pivot(index="technology", columns="year", values="count").fillna(0).astype(int)
df_year_tech_reset = df_year_tech.reset_index()
# add total
df_year_tech_reset["total"] = df_year_tech_reset.select_dtypes(include="number").sum(axis=1)

# Year for Trustme subset only (reliable)
df_trustme = df_clean[df_clean["source"]=="trustme"].copy()
# year already parsed as float
year_trustme = df_trustme["year"].value_counts().sort_index().reset_index()
year_trustme.columns = ["year","count"]
if not year_trustme.empty:
    year_trustme["pct"] = (year_trustme["count"]/len(df_trustme)*100).round(2)

# 10 Raw sample anonymized (100 rows each)
sample_tele = df_tele[["date","company","job_title","city","remote","contract_type","seniority","technologies"]].sample(n=min(100, len(df_tele)), random_state=42)
sample_clean = df_clean[["title","company","techs_norm","level_norm","location","remote","source"]].sample(n=min(100, len(df_clean)), random_state=42)
sample_clean = sample_clean.rename(columns={"title":"job_title","techs_norm":"technologies","level_norm":"seniority","location":"city"})

# Write Excel
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

sheets = {
    "00_overview": df_overview,
    "01_tech_freq_tele": tech_freq_tele,
    "01b_tech_freq_web": tech_freq_clean,
    "02_seniority_tele": df_senior_tele,
    "02b_seniority_web": df_senior_clean,
    "03_seniority_x_tech_tele": df_senior_tech_tele,
    "03b_seniority_x_tech_web": df_senior_tech_clean,
    "04_location_tele": loc_tele,
    "04b_location_web": loc_clean,
    "05_remote_tele": rem_tele,
    "05b_remote_web": rem_clean,
    "06_companies_tele": comp_tele,
    "06b_companies_web": comp_clean,
    "07_contract_tele": contract_tele,
    "07b_contract_web": contract_clean,
    "08_year_tele": year_tele,
    "08b_year_trustme": year_trustme if not year_trustme.empty else pd.DataFrame({"note":["No year data"]}),
    "08c_year_x_tech_tele": df_year_tech_reset,
    "09_sample_tele100": sample_tele,
    "09b_sample_web100": sample_clean,
}

with pd.ExcelWriter(OUT_XLSX, engine="openpyxl") as writer:
    for name, df in sheets.items():
        df.to_excel(writer, sheet_name=name[:31], index=False)

# Style header
from openpyxl import load_workbook
wb = load_workbook(OUT_XLSX)
header_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
header_font = Font(color="FFFFFF", bold=True, size=10)
for ws in wb.worksheets:
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    # autofit
    for col in ws.columns:
        maxlen = 0
        col_letter = col[0].column_letter
        for c in col:
            try:
                l = len(str(c.value))
                if l>maxlen: maxlen=l
            except: pass
        ws.column_dimensions[col_letter].width = min(maxlen+4, 40)
    ws.freeze_panes = "A2"
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.sheet_properties.pageSetUpPr.orientation = "landscape"

# Add README sheet first
ws0 = wb.create_sheet("README", 0)
ws0["A1"] = "Algerian Developer Job Market — Metrics for Graphs (Neutral)"
ws0["A1"].font = Font(bold=True, size=14, color="0F172A")
ws0["A2"] = "Sources: Telegram Tech Jobs Occean (1191 jobs, 2024-04-21 -> 2026-08-26) + Web (Trustme/Emploitic/LinkedIn, 319 dev-filtered). This file is NEUTRAL - no stack advice."
ws0["A3"] = "Each sheet is tidy (one row = one category). Use for pivot charts. See data/README.md for field definitions."
ws0["A4"] = f"Generated: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M')} | Telegram N=1191, Web N=319"
ws0["A5"] = "For combined total view: Telegram is primary (larger, dated). Web is secondary (Trustme has year, Emploitic/LinkedIn often no year)."
ws0.sheet_properties.pageSetUpPr.fitToPage = True
for r in range(1,6):
    ws0.row_dimensions[r].height = 18
ws0.column_dimensions["A"].width = 140

wb.save(OUT_XLSX)

# Also export CSVs
for name, df in sheets.items():
    df.to_csv(CSV_DIR / f"{name}.csv", index=False, encoding="utf-8-sig")

print(f"Done. Excel: {OUT_XLSX} ({OUT_XLSX.stat().st_size/1024:.1f} KB)")
print(f"CSVs: {CSV_DIR} ({len(list(CSV_DIR.glob('*.csv')))} files)")
# Print quick stats for verification
print("\nSheets summary:")
for name, df in sheets.items():
    print(f"  {name:30s} {df.shape}")
