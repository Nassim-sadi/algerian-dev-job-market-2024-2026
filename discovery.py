import itertools
import csv
import time
import random
import hashlib
import requests
from bs4 import BeautifulSoup
from tqdm import tqdm
from config import (
    TECHNOLOGIES, LOCATIONS, TITLES_EN, TITLES_FR,
    DATE_RANGES, USER_AGENTS, REQUEST_DELAY, MAX_RETRIES, TIMEOUT,
)


def get_random_ua():
    return random.choice(USER_AGENTS)


def make_headers():
    return {
        "User-Agent": get_random_ua(),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9,fr;q=0.8,ar;q=0.7",
    }


def generate_queries():
    queries = []

    # tech + location combos
    for tech in TECHNOLOGIES:
        for loc in LOCATIONS:
            queries.append(f'"Développeur" "{tech}" "{loc}"')
            queries.append(f'"Developer" "{tech}" "{loc}"')

    # title + location combos
    for title in TITLES_FR:
        for loc in LOCATIONS[:4]:
            queries.append(f'"{title}" "{loc}"')

    for title in TITLES_EN:
        for loc in LOCATIONS[:4]:
            queries.append(f'"{title}" "{loc}"')

    # site-specific for LinkedIn
    for tech in ["Laravel", "React", "Vue", "Flutter", "WordPress", "Node.js", "Python", "Java", "Angular", "Odoo"]:
        queries.append(f'site:linkedin.com/jobs "{tech}" "Algérie"')

    # site-specific for Ouedkniss
    for tech in ["Laravel", "React", "Vue", "WordPress", "PHP", "Odoo", "Flutter"]:
        queries.append(f'site:ouedkniss.com "{tech}" développeur')

    # date-filtered queries for LinkedIn
    for tech in ["Laravel", "React", "Vue", "Flutter", "WordPress", "PHP", "Python", "Java", "Angular", "Node.js", "Full Stack", "Odoo"]:
        for start, end in DATE_RANGES:
            queries.append(
                f'site:linkedin.com/jobs/view "{tech}" "Algérie" after:{start} before:{end}'
            )

    return list(set(queries))


def search_ddg_lite(query, max_results=15):
    """Search using DuckDuckGo Lite (HTML version) - works well, no JS needed."""
    results = []
    url = "https://lite.duckduckgo.com/lite/"
    data = {"q": query}

    for attempt in range(MAX_RETRIES):
        try:
            resp = requests.post(url, data=data, headers=make_headers(), timeout=TIMEOUT)
            if resp.status_code == 200:
                soup = BeautifulSoup(resp.text, "lxml")
                for link in soup.select("a.result-link"):
                    href = link.get("href", "")
                    text = link.get_text(strip=True)
                    if href and text:
                        # DDG lite sometimes wraps URLs
                        if href.startswith("//"):
                            href = "https:" + href
                        results.append({
                            "url": href,
                            "title": text,
                            "snippet": "",
                            "query": query,
                            "source_engine": "duckduckgo_lite",
                        })
                        if len(results) >= max_results:
                            break
                break
            elif resp.status_code == 429:
                wait = REQUEST_DELAY * (attempt + 2)
                print(f"  Rate limited, waiting {wait}s...")
                time.sleep(wait)
            else:
                print(f"  DDG lite returned {resp.status_code}")
                break
        except requests.RequestException as e:
            print(f"  Request error: {e}")
            time.sleep(REQUEST_DELAY)

    return results


def url_hash(url):
    """Create a fingerprint for deduplication."""
    clean = url.split("?")[0].split("#")[0].rstrip("/").lower()
    return hashlib.md5(clean.encode()).hexdigest()


def run_discovery(output_file="data/discovery_raw.csv"):
    queries = generate_queries()
    print(f"Generated {len(queries)} unique queries")

    # sample if too many (full set is 1100+, we can cap to control time)
    if len(queries) > 500:
        sampled = random.sample(queries, 500)
        print(f"Sampled {len(sampled)} queries for this run")
    else:
        sampled = queries

    all_results = []
    seen_hashes = set()

    for query in tqdm(sampled, desc="Searching DDG"):
        results = search_ddg_lite(query)

        for r in results:
            h = url_hash(r["url"])
            if h not in seen_hashes:
                seen_hashes.add(h)
                all_results.append(r)

        time.sleep(REQUEST_DELAY + random.uniform(0, 1))

    with open(output_file, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["url", "title", "snippet", "query", "source_engine"])
        writer.writeheader()
        writer.writerows(all_results)

    print(f"Discovery complete: {len(all_results)} unique URLs saved to {output_file}")
    return all_results


if __name__ == "__main__":
    run_discovery()
