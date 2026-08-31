import csv
import re
import time
import random
import hashlib
import requests
from bs4 import BeautifulSoup
from tqdm import tqdm
from config import TECH_PATTERNS, USER_AGENTS, REQUEST_DELAY, MAX_RETRIES, TIMEOUT


def get_random_ua():
    return random.choice(USER_AGENTS)


def make_headers():
    return {
        "User-Agent": get_random_ua(),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9,fr;q=0.8,ar;q=0.7",
    }


def fetch_page(url):
    for attempt in range(MAX_RETRIES):
        try:
            resp = requests.get(url, headers=make_headers(), timeout=TIMEOUT)
            if resp.status_code == 200:
                return resp.text
            elif resp.status_code == 429:
                time.sleep(REQUEST_DELAY * (attempt + 2))
            elif resp.status_code == 403:
                return None
        except requests.RequestException:
            time.sleep(REQUEST_DELAY)
    return None


def detect_technologies(text):
    text_lower = text.lower()
    found = []
    for tech, patterns in TECH_PATTERNS.items():
        if any(re.search(r'\b' + re.escape(p) + r'\b', text_lower) for p in patterns):
            found.append(tech)
    return found


def extract_level(text):
    text_lower = text.lower()
    if any(w in text_lower for w in ["senior", "lead", "principal", "architect", "expert"]):
        return "senior"
    elif any(w in text_lower for w in ["mid", "intermediate", "confirmé", "3+ ans", "3 ans", "5+ ans", "5 ans"]):
        return "mid"
    elif any(w in text_lower for w in ["junior", "entry", "débutant", "0-2 ans", "1-2 ans", "stagiaire", "intern"]):
        return "junior"
    return "unknown"


def extract_experience(text):
    text_lower = text.lower()
    patterns = [
        r'(\d+)\+?\s*(?:ans|years?|années?)',
        r'(\d+)\s*-\s*\d+\s*(?:ans|years?|années?)',
        r'(?:expérience|experience)\s*[:\s]*(\d+)',
    ]
    for p in patterns:
        m = re.search(p, text_lower)
        if m:
            return m.group(0).strip()
    return ""


def extract_salary(text):
    text_lower = text.lower()
    patterns = [
        r'(\d[\d\s]*(?:DA|dzd|dinar|mad|€|\$|eur|usd))',
        r'((?:DA|dzd|dinar|mad|€|\$)\s*\d[\d\s]*)',
        r'(\d[\d\s]*[-–]\s*\d[\d\s]*(?:DA|dzd|dinar|mad|€|\$|eur|usd)?)',
        r'((?:DA|dzd|dinar|mad|€|\$)\s*\d[\d\s]*[-–]\s*\d[\d\s]*)',
    ]
    for p in patterns:
        m = re.search(p, text_lower)
        if m:
            return m.group(0).strip()
    return ""


def extract_location(text):
    text_lower = text.lower()
    cities = [
        "alger", "oran", "constantine", "sétif", "setif", "batna", "annaba",
        "tlemcen", "béjaïa", "bejaia", "biskra", "tizi ouzou", "blida",
        "chlef", "djelfa", "ghardaia", "mostaganem", "msila", "tiaret",
        "bouira", "jijel", "skikda", "guelma", "relizane",
        "algiers", "algérie", "algeria",
    ]
    for city in cities:
        if city in text_lower:
            return city.title()
    return ""


def extract_remote(text):
    text_lower = text.lower()
    if any(w in text_lower for w in ["remote", "télétravail", "distanciel", "from home", "à distance"]):
        return "remote"
    elif any(w in text_lower for w in ["hybrid", "hybride"]):
        return "hybrid"
    elif any(w in text_lower for w in ["onsite", "on-site", "sur site", "bureau"]):
        return "onsite"
    return ""


def fingerprint(company, title, location):
    raw = f"{company.lower().strip()}|{title.lower().strip()}|{location.lower().strip()}"
    return hashlib.md5(raw.encode()).hexdigest()


def scrape_linkedin_job(url):
    html = fetch_page(url)
    if not html:
        return None

    soup = BeautifulSoup(html, "lxml")

    title = ""
    company = ""
    description = ""

    h1 = soup.select_one("h1")
    if h1:
        title = h1.get_text(strip=True)

    company_el = soup.select_one("a.topcard__org-name-link") or soup.select_one(".topcard__name")
    if company_el:
        company = company_el.get_text(strip=True)

    desc_el = soup.select_one(".description__text") or soup.select_one(".show-more-less-html__markup")
    if desc_el:
        description = desc_el.get_text(" ", strip=True)

    if not title:
        return None

    return {
        "title": title,
        "company": company,
        "description": description,
        "full_text": f"{title} {company} {description}",
    }


def scrape_ouedkniss(url):
    html = fetch_page(url)
    if not html:
        return None

    soup = BeautifulSoup(html, "lxml")

    title = ""
    company = ""
    description = ""

    h1 = soup.select_one("h1") or soup.select_one(".ad-title")
    if h1:
        title = h1.get_text(strip=True)

    company_el = soup.select_one(".advertiser-name") or soup.select_one(".company-name")
    if company_el:
        company = company_el.get_text(strip=True)

    desc_el = soup.select_one(".ad-description") or soup.select_one(".description")
    if desc_el:
        description = desc_el.get_text(" ", strip=True)

    if not title:
        title_tag = soup.title
        if title_tag:
            title = title_tag.get_text(strip=True)

    return {
        "title": title,
        "company": company,
        "description": description,
        "full_text": f"{title} {company} {description}",
    }


def scrape_generic(url):
    html = fetch_page(url)
    if not html:
        return None

    soup = BeautifulSoup(html, "lxml")

    title = ""
    if soup.title:
        title = soup.title.get_text(strip=True)

    h1 = soup.select_one("h1")
    if h1:
        title = h1.get_text(strip=True)

    # get main content, strip scripts/styles
    for tag in soup(["script", "style", "nav", "footer", "header"]):
        tag.decompose()

    body = soup.body
    description = body.get_text(" ", strip=True) if body else ""

    # truncate to avoid huge blobs
    description = description[:5000]

    if not title:
        return None

    return {
        "title": title,
        "company": "",
        "description": description,
        "full_text": f"{title} {description}",
    }


def scrape_url(url):
    if "linkedin.com" in url:
        return scrape_linkedin_job(url)
    elif "ouedkniss.com" in url:
        return scrape_ouedkniss(url)
    else:
        return scrape_generic(url)


def run_extraction(input_file="data/discovery_raw.csv", output_file="data/jobs_raw.csv"):
    with open(input_file, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        urls = list(reader)

    print(f"Loaded {len(urls)} URLs from discovery")

    jobs = []
    seen_fps = set()

    for row in tqdm(urls, desc="Scraping"):
        url = row["url"]
        scraped = scrape_url(url)

        if scraped and scraped["title"]:
            fp = fingerprint(scraped["company"], scraped["title"], "")
            if fp not in seen_fps:
                seen_fps.add(fp)
                techs = detect_technologies(scraped["full_text"])

                jobs.append({
                    "url": url,
                    "title": scraped["title"],
                    "company": scraped["company"],
                    "description": scraped["description"][:2000],
                    "technologies": ",".join(techs),
                    "level": extract_level(scraped["full_text"]),
                    "experience": extract_experience(scraped["full_text"]),
                    "salary": extract_salary(scraped["full_text"]),
                    "location": extract_location(scraped["full_text"]),
                    "remote": extract_remote(scraped["full_text"]),
                    "source_query": row.get("query", ""),
                    "source_engine": row.get("source_engine", ""),
                })

        time.sleep(REQUEST_DELAY + random.uniform(0, 1))

    fieldnames = [
        "url", "title", "company", "description", "technologies",
        "level", "experience", "salary", "location", "remote",
        "source_query", "source_engine",
    ]

    with open(output_file, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(jobs)

    print(f"Extraction complete: {len(jobs)} jobs saved to {output_file}")
    return jobs


if __name__ == "__main__":
    run_extraction()
