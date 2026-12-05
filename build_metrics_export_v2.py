"""
V2 — Smart metrics for graphing. Fixes v1 issues:
1) Git as #1 — separate stacks vs tools (exclude Git/GitHub/Jira/Agile etc from stack ranking)
2) Location duplicates — normalize web locations via CITY_MAP (collapse Alger variants)

Outputs: data/exports/metrics_for_graphs_v2.xlsx (21 sheets) + data/exports/csv_v2/*.csv
+ docs/metrics_v2.md changelog

Neutral — no advice.
"""
import pandas as pd
from collections import Counter
from pathlib import Path
import re

BASE = Path(__file__).resolve().parent
TELE = BASE / "data/telegram_jobs.csv"
CLEAN = BASE / "data/jobs_clean.csv"
OUT_XLSX = BASE / "data/exports/metrics_for_graphs_v2.xlsx"
CSV_DIR = BASE / "data/exports/csv_v2"
DOC = BASE / "docs/metrics_v2.md"

CSV_DIR.mkdir(parents=True, exist_ok=True)
DOC.parent.mkdir(parents=True, exist_ok=True)

# === Import CITY_MAP + normalize_city from parse_telegram.py (reuse same logic) ===
import sys
sys.path.insert(0, str(BASE))
from parse_telegram import CITY_MAP, normalize_city  # reuse exact map 354-540 + logic 543-571

# === Tech taxonomy fix ===
# Tools/methodologies to EXCLUDE from "Top Stacks" ranking (they co-occur and inflate)
STACK_EXCLUDE = {
    # VCS / collab
    "Git", "GitHub", "GitLab", "Jira", "Confluence", "Trello", "Postman",
    # Methodologies / soft
    "Agile", "Scrum",
    # Generic web markers that are not stacks
    "HTML/CSS", "REST API", "CI/CD", "GitLab CI", "Jenkins",  # keep Docker/K8s as infra if desired — but keep separate
    # Office / design
    "Figma", "Adobe XD", "Photoshop", "Illustrator", "Canva", "Office", "Office 365", "Excel",
    # SQL generic (keep specific DBs)
    "SQL",
}

# For web clean, names are different case but same canonical after TECH_ALIASES:
WEB_EXCLUDE = {"Git", "GitHub", "GitLab", "Jira", "Confluence", "Agile", "Scrum", "Jenkins", "GitLab CI", "Postman", "Figma", "Adobe XD", "SQL", "Trello", "Office", "Office 365", "Excel", "Artifactory", "Nexus", "Power Platform", "SharePoint"}

# Stacks we DO want in ranking (keep infra DB separate for clarity)
# We'll produce 3 sheets: stacks_only, infra/tools

df_tele = pd.read_csv(TELE, encoding="utf-8")
df_clean = pd.read_csv(CLEAN, encoding="utf-8")

def pct(c, total): return round(c/total*100,2) if total else 0

# === 1. Tech frequency smart ===
# Telegram
tele_counter = Counter()
for t in df_tele["technologies"].dropna():
    for x in str(t).split(","):
        x=x.strip()
        if x: tele_counter[x]+=1

# Filtered stacks only
tele_stacks = {k:v for k,v in tele_counter.items() if k not in STACK_EXCLUDE}
# Also exclude Docker/K8s from pure stack if you want — but keep for now; move to infra sheet if needed
# Let's split: frameworks/languages/ERP/mobile vs infra vs tools
INFRA = {"Docker", "Kubernetes", "AWS", "Azure", "GCP", "NGINX", "Linux", "Redis", "MongoDB", "MySQL", "PostgreSQL", "Firebase", "Oracle", "MariaDB", "SQLite", "Elasticsearch", "Terraform", "Ansible", "Jenkins"}
TOOLS = STACK_EXCLUDE

tele_stacks_only = {k:v for k,v in tele_counter.items() if k not in TOOLS and k not in INFRA}
tele_infra = {k:v for k,v in tele_counter.items() if k in INFRA}
tele_tools = {k:v for k,v in tele_counter.items() if k in TOOLS}

df_tele_stacks = pd.DataFrame([{"technology": k, "count": v, "pct_of_1191": pct(v, len(df_tele))} for k,v in Counter(tele_stacks_only).most_common(30)])
df_tele_infra = pd.DataFrame([{"technology": k, "count": v, "pct_of_1191": pct(v, len(df_tele))} for k,v in Counter(tele_infra).most_common(20)])
df_tele_tools = pd.DataFrame([{"technology": k, "count": v, "pct_of_1191": pct(v, len(df_tele))} for k,v in Counter(tele_tools).most_common(20)])
# Keep original full for reference
df_tele_full = pd.DataFrame([{"technology": k, "count": v, "pct_of_1191": pct(v, len(df_tele))} for k,v in tele_counter.most_common(30)])

# Web clean
clean_counter = Counter()
for t in df_clean["techs_norm"].dropna():
    for x in str(t).split("|"):
        x=x.strip()
        if x: clean_counter[x]+=1

clean_stacks_only = {k:v for k,v in clean_counter.items() if k not in WEB_EXCLUDE and k not in INFRA}
clean_infra = {k:v for k,v in clean_counter.items() if k in INFRA}
clean_tools = {k:v for k,v in clean_counter.items() if k in WEB_EXCLUDE}

df_clean_stacks = pd.DataFrame([{"technology": k, "count": v, "pct_of_319": pct(v, len(df_clean))} for k,v in Counter(clean_stacks_only).most_common(30)])
df_clean_infra = pd.DataFrame([{"technology": k, "count": v, "pct_of_319": pct(v, len(df_clean))} for k,v in Counter(clean_infra).most_common(20)])
df_clean_tools = pd.DataFrame([{"technology": k, "count": v, "pct_of_319": pct(v, len(df_clean))} for k,v in Counter(clean_tools).most_common(20)])
df_clean_full = pd.DataFrame([{"technology": k, "count": v, "pct_of_319": pct(v, len(df_clean))} for k,v in clean_counter.most_common(30)])

# === 2. Location normalized ===
# Telegram already normalized, just show for ref
df_loc_tele = df_tele["city"].value_counts().reset_index()
df_loc_tele.columns = ["city","count"]
df_loc_tele["pct"] = (df_loc_tele["count"]/len(df_tele)*100).round(2)

# Web: normalize via CITY_MAP
def norm_web_location(raw):
    if pd.isna(raw) or str(raw).strip()=="":
        return "Non-spécifié"
    # use same normalize_city logic — it handles alger/algiers/bab ezzouar etc
    return normalize_city(str(raw))

df_clean["city_norm"] = df_clean["location"].apply(norm_web_location)
df_loc_web_raw = df_clean["location"].fillna("Non-spécifié").replace("", "Non-spécifié").value_counts().reset_index()
df_loc_web_raw.columns = ["city_raw","count"]
df_loc_web_raw["pct"] = (df_loc_web_raw["count"]/len(df_clean)*100).round(2)

df_loc_web_norm = df_clean["city_norm"].value_counts().reset_index()
df_loc_web_norm.columns = ["city","count"]
df_loc_web_norm["pct"] = (df_loc_web_norm["count"]/len(df_clean)*100).round(2)

# === 3. Seniority etc (same as v1 but keep) ===
def seniority_table(df, col):
    vc = df[col].value_counts(dropna=False)
    total = len(df)
    order = ["junior","mid","senior","lead","intern","unknown","expert"]
    rows=[]
    for lvl in order:
        if lvl in vc:
            rows.append({"seniority": lvl, "count": int(vc[lvl]), "pct": round(int(vc[lvl])/total*100,2)})
    for lvl,c in vc.items():
        if str(lvl) not in [r["seniority"] for r in rows]:
            rows.append({"seniority": str(lvl), "count": int(c), "pct": round(int(c)/total*100,2)})
    return pd.DataFrame(rows).sort_values("count", ascending=False)

df_sen_tele = seniority_table(df_tele, "seniority")
df_sen_clean = seniority_table(df_clean, "level_norm")

# Seniority x tech (stacks only)
key_stacks_tele = [t for t,_ in Counter(tele_stacks_only).most_common(12)]
rows=[]
for tech in key_stacks_tele:
    mask = df_tele["technologies"].fillna("").apply(lambda s: tech in [x.strip() for x in str(s).split(",")])
    sub = df_tele[mask]
    total=len(sub)
    vc=sub["seniority"].value_counts()
    rows.append({"technology": tech, "total_jobs": total, "junior": int(vc.get("junior",0)), "mid": int(vc.get("mid",0)), "senior": int(vc.get("senior",0)), "lead": int(vc.get("lead",0)), "intern": int(vc.get("intern",0)), "unknown": int(vc.get("unknown",0)), "junior_pct": pct(int(vc.get("junior",0)), total)})
df_sen_x_tech_tele = pd.DataFrame(rows).sort_values("total_jobs", ascending=False)

key_stacks_clean = [t for t,_ in Counter(clean_stacks_only).most_common(12)]
rows2=[]
for tech in key_stacks_clean:
    mask = df_clean["techs_norm"].fillna("").apply(lambda s: tech in [x.strip() for x in str(s).split("|")])
    sub = df_clean[mask]
    total=len(sub)
    vc=sub["level_norm"].value_counts()
    rows2.append({"technology": tech, "total_jobs": total, "junior": int(vc.get("junior",0)), "mid": int(vc.get("mid",0)), "senior": int(vc.get("senior",0)), "unknown": int(vc.get("unknown",0)), "junior_pct": pct(int(vc.get("junior",0)), total)})
df_sen_x_tech_clean = pd.DataFrame(rows2).sort_values("total_jobs", ascending=False)

# Other sheets (remote, companies, contract, year) — same as v1
df_remote_tele = df_tele["remote"].value_counts().reset_index()
df_remote_tele.columns=["remote","count"]
df_remote_tele["pct"]=(df_remote_tele["count"]/len(df_tele)*100).round(2)
df_remote_clean = df_clean["remote"].fillna("non-spécifié").replace("", "non-spécifié").value_counts().reset_index()
df_remote_clean.columns=["remote","count"]
df_remote_clean["pct"]=(df_remote_clean["count"]/len(df_clean)*100).round(2)

df_comp_tele = df_tele["company"].value_counts().head(20).reset_index()
df_comp_tele.columns=["company","count"]
df_comp_tele["pct"]=(df_comp_tele["count"]/len(df_tele)*100).round(2)
df_comp_clean = df_clean["company"].fillna("Unknown").replace("", "Unknown").value_counts().head(20).reset_index()
df_comp_clean.columns=["company","count"]
df_comp_clean["pct"]=(df_comp_clean["count"]/len(df_clean)*100).round(2)

df_contract_tele = df_tele["contract_type"].value_counts().reset_index()
df_contract_tele.columns=["contract_type","count"]
df_contract_tele["pct"]=(df_contract_tele["count"]/len(df_tele)*100).round(2)
df_contract_clean = df_clean["contract"].fillna("Unknown").replace("", "Unknown").value_counts().reset_index()
df_contract_clean.columns=["contract","count"]
df_contract_clean["pct"]=(df_contract_clean["count"]/len(df_clean)*100).round(2)

df_tele["year"] = pd.to_datetime(df_tele["date"], errors="coerce").dt.year
df_year_tele = df_tele["year"].value_counts().sort_index().reset_index()
df_year_tele.columns=["year","count"]
df_year_tele["pct"]=(df_year_tele["count"]/len(df_tele)*100).round(2)
# year x tech (stacks only top 6)
top6=[t for t,_ in Counter(tele_stacks_only).most_common(6)]
year_tech=[]
for tech in top6:
    for y in sorted(df_tele["year"].dropna().unique()):
        c = ((df_tele["year"]==y) & df_tele["technologies"].fillna("").apply(lambda s: tech in [x.strip() for x in str(s).split(",")])).sum()
        year_tech.append({"technology": tech, "year": int(y), "count": int(c)})
df_year_x_tech = pd.DataFrame(year_tech).pivot(index="technology", columns="year", values="count").fillna(0).astype(int).reset_index()
df_year_x_tech["total"]=df_year_x_tech.select_dtypes(include="number").sum(axis=1)

# Overview diff
df_overview = pd.DataFrame([
    {"version": "v1 (dumped)", "issue": "Git #1 (33%) — counted as stack", "fix": "Exclude Git/GitHub/Jira/Agile/HTML-CSS/REST-API/CI-CD from stack ranking"},
    {"version": "v1", "issue": "Web location 04b: Alger split 4-5 ways (Alger / Alger, Algeria / Algiers / Algeria)", "fix": "Normalize via CITY_MAP (Alger suburbs → Alger): 34 → collapsed"},
    {"version": "v2 (smart)", "issue": "New sheets: stacks_only / infra / tools separated", "fix": "6 vs 1 tech sheet; location normalized sheet added"},
])

# Build Excel
sheets = {
    "00_overview_diff": df_overview,
    "01_tele_full_raw": df_tele_full,
    "01_tele_stacks": df_tele_stacks,
    "01_tele_infra": df_tele_infra,
    "01_tele_tools": df_tele_tools,
    "01b_web_full_raw": df_clean_full,
    "01b_web_stacks": df_clean_stacks,
    "01b_web_infra": df_clean_infra,
    "01b_web_tools": df_clean_tools,
    "02_seniority_tele": df_sen_tele,
    "02b_seniority_web": df_sen_clean,
    "03_seniority_x_stack_tele": df_sen_x_tech_tele,
    "03b_seniority_x_stack_web": df_sen_x_tech_clean,
    "04_location_tele": df_loc_tele.head(30),
    "04b_loc_web_raw": df_loc_web_raw,
    "04b_loc_web_norm": df_loc_web_norm,
    "05_remote_tele": df_remote_tele,
    "05b_remote_web": df_remote_clean,
    "06_companies_tele": df_comp_tele,
    "06b_companies_web": df_comp_clean,
    "07_contract_tele": df_contract_tele,
    "07b_contract_web": df_contract_clean,
    "08_year_tele": df_year_tele,
    "08_year_x_stack_tele": df_year_x_tech,
}

from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl import load_workbook

with pd.ExcelWriter(OUT_XLSX, engine="openpyxl") as w:
    for n,df in sheets.items():
        df.to_excel(w, sheet_name=n[:31], index=False)

wb=load_workbook(OUT_XLSX)
hdr_fill=PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
hdr_font=Font(color="FFFFFF", bold=True, size=10)
for ws in wb.worksheets:
    for c in ws[1]:
        c.fill=hdr_fill; c.font=hdr_font; c.alignment=Alignment(horizontal="center", vertical="center", wrap_text=True)
    for col in ws.columns:
        ml=max(len(str(c.value or "")) for c in col)
        ws.column_dimensions[col[0].column_letter].width=min(ml+4, 40)
    ws.freeze_panes="A2"
    ws.sheet_properties.pageSetUpPr.fitToPage=True

ws0=wb.create_sheet("README",0)
ws0["A1"]="Metrics v2 — Smart (fixed dumping issues)"
ws0["A1"].font=Font(bold=True, size=14, color="0F172A")
ws0["A2"]="Fixes: (1) Git no longer #1 — stacks vs infra vs tools split (see 01_*_stacks). Use stacks sheets for framework demand. (2) Locations normalized via CITY_MAP — see 04b_loc_web_raw vs 04b_loc_web_norm (Alger collapsed)."
ws0["A3"]="Sources: Telegram 1191 (2024-04-21→2026-08-26) + Web 319 (Trustme/Emploitic/LinkedIn). Neutral."
ws0["A4"]=f"Generated {pd.Timestamp.now():%Y-%m-%d %H:%M} | v1 kept as metrics_for_graphs.xlsx"
ws0.column_dimensions["A"].width=150
for r in range(1,5): ws0.row_dimensions[r].height=18
wb.save(OUT_XLSX)

for n,df in sheets.items():
    df.to_csv(CSV_DIR / f"{n}.csv", index=False, encoding="utf-8-sig")

print(f"Done v2: {OUT_XLSX} ({OUT_XLSX.stat().st_size/1024:.1f} KB)")
for n,df in sheets.items():
    print(f"  {n:30s} {df.shape}")
# Print key diffs
print("\nTop stacks tele (smart):")
print(df_tele_stacks.head(8).to_string(index=False))
print("\nLocation web raw top 8:")
print(df_loc_web_raw.head(8).to_string(index=False))
print("\nLocation web NORM top 8:")
print(df_loc_web_norm.head(10).to_string(index=False))
