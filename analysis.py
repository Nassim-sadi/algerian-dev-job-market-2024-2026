import pandas as pd
import json
from collections import Counter


def load_jobs(path="data/jobs_raw.csv"):
    df = pd.read_csv(path)
    print(f"Loaded {len(df)} jobs")
    return df


def technology_frequency(df):
    techs = []
    for t in df["technologies"].dropna():
        techs.extend([x.strip() for x in t.split(",") if x.strip()])
    counts = Counter(techs)
    return pd.Series(counts).sort_values(ascending=False)


def technology_by_year(df):
    # extract year from source_query date patterns or URL
    def extract_year(row):
        q = str(row.get("source_query", ""))
        for y in ["2024", "2025", "2026"]:
            if y in q:
                return int(y)
        url = str(row.get("url", ""))
        for y in ["2024", "2025", "2026"]:
            if y in url:
                return int(y)
        return None

    df = df.copy()
    df["year"] = df.apply(extract_year, axis=1)

    results = {}
    for _, row in df.dropna(subset=["year"]).iterrows():
        year = int(row["year"])
        techs = [t.strip() for t in str(row["technologies"]).split(",") if t.strip()]
        for tech in techs:
            key = (year, tech)
            results[key] = results.get(key, 0) + 1

    rows = []
    for (year, tech), count in sorted(results.items()):
        rows.append({"year": year, "technology": tech, "count": count})

    return pd.DataFrame(rows)


def level_distribution(df):
    return df["level"].value_counts()


def location_distribution(df):
    locs = df[df["location"] != ""]["location"].value_counts()
    return locs


def remote_distribution(df):
    return df["remote"].value_counts()


def company_frequency(df):
    companies = df[df["company"] != ""]["company"].value_counts().head(20)
    return companies


def salary_analysis(df):
    salaries = df[df["salary"] != ""]["salary"]
    print(f"\nJobs with salary info: {len(salaries)} / {len(df)}")
    if len(salaries) > 0:
        print("\nSalary samples:")
        for s in salaries.head(10):
            print(f"  {s}")
    return salaries


def experience_distribution(df):
    exps = df[df["experience"] != ""]["experience"].value_counts()
    return exps


def generate_report(df, output_file="data/report.md"):
    lines = []
    lines.append("# Algerian Developer Job Market Analysis (2024-2026)\n")

    lines.append(f"**Total jobs collected: {len(df)}**\n")

    lines.append("## Technology Frequency\n")
    tech_freq = technology_frequency(df)
    lines.append(tech_freq.to_markdown())
    lines.append("")

    lines.append("## Technology by Year (Trend)\n")
    tech_year = technology_by_year(df)
    if not tech_year.empty:
        pivot = tech_year.pivot_table(index="technology", columns="year", values="count", fill_value=0)
        lines.append(pivot.to_markdown())
        lines.append("")
    else:
        lines.append("No year data available.\n")

    lines.append("## Experience Level Distribution\n")
    levels = level_distribution(df)
    lines.append(levels.to_markdown())
    lines.append("")

    lines.append("## Location Distribution\n")
    locs = location_distribution(df)
    lines.append(locs.to_markdown())
    lines.append("")

    lines.append("## Remote/Onsite Distribution\n")
    remote = remote_distribution(df)
    lines.append(remote.to_markdown())
    lines.append("")

    lines.append("## Top Companies Hiring\n")
    companies = company_frequency(df)
    lines.append(companies.to_markdown())
    lines.append("")

    lines.append("## Salary Information\n")
    salary_analysis(df)
    lines.append("")

    lines.append("## Experience Requirements\n")
    exps = experience_distribution(df)
    lines.append(exps.to_markdown())
    lines.append("")

    report = "\n".join(lines)

    with open(output_file, "w", encoding="utf-8") as f:
        f.write(report)

    print(f"\nReport saved to {output_file}")
    return report


def run_analysis(input_file="data/jobs_raw.csv"):
    df = load_jobs(input_file)
    report = generate_report(df)
    print(report)
    return df


if __name__ == "__main__":
    run_analysis()
