"""
Algerian Developer Job Market Scraper - Expanded version
Scrapes emploitic.com with proper pagination across many search terms.
"""
import requests
import csv
import re
import time
import random
import hashlib
import os
from bs4 import BeautifulSoup
from tqdm import tqdm
from config import TECH_PATTERNS, USER_AGENTS, REQUEST_DELAY, TIMEOUT


HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36',
    'Accept-Language': 'fr-FR,fr;q=0.9,en;q=0.8',
}


def fetch(url, **kwargs):
    for attempt in range(3):
        try:
            resp = requests.get(url, headers=HEADERS, timeout=TIMEOUT, **kwargs)
            if resp.status_code == 200:
                return resp
            elif resp.status_code == 429:
                time.sleep(5 * (attempt + 1))
        except requests.RequestException:
            time.sleep(3)
    return None


def detect_technologies(text):
    text_lower = text.lower()
    found = []
    for tech, patterns in TECH_PATTERNS.items():
        if any(re.search(r'\b' + re.escape(p) + r'\b', text_lower) for p in patterns):
            found.append(tech)
    return found


def extract_level(text):
    t = text.lower()
    if any(w in t for w in ['senior', 'lead', 'principal', 'architect', 'expert', 'expérimenté']):
        return 'senior'
    elif any(w in t for w in ['confirmé', 'intermédiaire', '3+ ans', '3 ans', '5+ ans', '5 ans', '6 à 10']):
        return 'mid'
    elif any(w in t for w in ['junior', 'entry', 'débutant', '0-2', '1-2 ans', 'stagiaire', 'intern', 'jeune diplômé']):
        return 'junior'
    return 'unknown'


def extract_experience(text):
    t = text.lower()
    patterns = [
        r'(\d+)\+?\s*(?:ans|years?|années?)',
        r'(\d+)\s*[-–]\s*\d+\s*(?:ans|years?|années?)',
    ]
    for p in patterns:
        m = re.search(p, t)
        if m:
            return m.group(0).strip()
    return ''


def extract_location(text):
    t = text.lower()
    cities = {
        'alger': 'Alger', 'oran': 'Oran', 'constantine': 'Constantine',
        'sétif': 'Sétif', 'setif': 'Sétif', 'batna': 'Batna',
        'annaba': 'Annaba', 'tlemcen': 'Tlemcen', 'béjaïa': 'Béjaïa',
        'bejaia': 'Béjaïa', 'biskra': 'Biskra', 'tizi ouzou': 'Tizi Ouzou',
        'blida': 'Blida', 'chlef': 'Chlef', 'djelfa': 'Djelfa',
        'ghardaia': 'Ghardaïa', 'mostaganem': 'Mostaganem',
        'msila': "M'Sila", 'tiaret': 'Tiaret', 'bouira': 'Bouira',
        'jijel': 'Jijel', 'skikda': 'Skikda', 'guelma': 'Guelma',
        'relizane': 'Relizane', 'oued smar': 'Alger',
        'bab ezzouar': 'Alger', 'el harrach': 'Alger',
        'mouzaiaville': 'Mouzaïa', 'mouzaia': 'Mouzaïa',
        'dély brahim': 'Alger', 'daïra': '',
    }
    for key, val in cities.items():
        if key in t and val:
            return val
    return ''


def extract_remote(text):
    t = text.lower()
    if any(w in t for w in ['remote', 'télétravail', 'distanciel', 'from home', 'à distance']):
        return 'remote'
    elif any(w in t for w in ['hybrid', 'hybride']):
        return 'hybrid'
    return ''


def fingerprint(title, company):
    raw = f"{title.lower().strip()}|{company.lower().strip()}"
    return hashlib.md5(raw.encode()).hexdigest()


def extract_company_from_url(url):
    if '/entreprises/' in url:
        parts = url.split('/entreprises/')
        if len(parts) > 1:
            slug = parts[1].split('/')[0]
            return slug.replace('-', ' ').title()
    return ''


def scrape_emploitic_page(url):
    """Scrape a single emploitic search page, return list of job dicts."""
    resp = fetch(url)
    if not resp:
        return [], False

    soup = BeautifulSoup(resp.text, 'lxml')
    links = soup.select('a[href*="/entreprises/"]')

    jobs = []
    for a in links:
        href = a.get('href', '')
        text = a.get_text(' ', strip=True)
        if text and len(text) > 10 and '/offres-d-emploi/' in href:
            full_url = f'https://emploitic.com{href}' if href.startswith('/') else href
            jobs.append({
                'url': full_url,
                'raw_text': text,
            })

    # Check if there are more pages
    has_more = len(links) >= 15  # emploitic shows ~20 per page

    return jobs, has_more


def scrape_emploitic_full(query, max_pages=10):
    """Scrape emploitic with proper pagination."""
    all_jobs = []
    seen_urls = set()

    for page in range(max_pages):
        url = f'https://emploitic.com/offres-d-emploi/q-{query}' if page == 0 else f'https://emploitic.com/offres-d-emploi/q-{query}?page={page}'

        jobs, has_more = scrape_emploitic_page(url)

        new_count = 0
        for j in jobs:
            url_clean = j['url'].split('?')[0]
            if url_clean not in seen_urls:
                seen_urls.add(url_clean)
                all_jobs.append(j)
                new_count += 1

        if new_count == 0 or not has_more:
            break

        time.sleep(REQUEST_DELAY + random.uniform(0, 0.5))

    return all_jobs


def scrape_emploitic_job_detail(url):
    """Get detailed info from a job page."""
    resp = fetch(url)
    if not resp:
        return None

    soup = BeautifulSoup(resp.text, 'lxml')
    text = soup.get_text(' ', strip=True)

    title = ''
    h1 = soup.select_one('h1')
    if h1:
        title = h1.get_text(strip=True)

    return {
        'title': title,
        'full_text': text[:5000],
    }


def run_scraper():
    os.makedirs('data', exist_ok=True)

    # Comprehensive search terms
    search_terms = [
        # Frameworks
        'laravel', 'react', 'vue', 'angular', 'flutter', 'nextjs',
        'nuxtjs', 'symfony', 'django', 'fastapi', 'nestJS',
        # Languages
        'php', 'python', 'java', 'javascript', 'typescript', 'csharp', 'dotnet',
        # Platforms
        'wordpress', 'odoo', 'shopify',
        # Roles
        'fullstack', 'full-stack', 'backend', 'frontend', 'mobile',
        'web', 'devops', 'data', 'ia',
        # General
        'developpeur', 'informaticien', 'ingenieur',
        # Specific combos
        'laravel-vue', 'react-node', 'php-mysql', 'python-django',
    ]

    all_raw = []

    print("=" * 60)
    print("SCRAPING EMPLOITIC.COM")
    print(f"Search terms: {len(search_terms)}")
    print("=" * 60)

    for term in tqdm(search_terms, desc="Scraping"):
        jobs = scrape_emploitic_full(term, max_pages=5)
        for j in jobs:
            j['search_query'] = term
        all_raw.extend(jobs)
        time.sleep(REQUEST_DELAY)

    # Deduplicate URLs
    seen_urls = set()
    unique = []
    for j in all_raw:
        url_clean = j['url'].split('?')[0]
        if url_clean not in seen_urls:
            seen_urls.add(url_clean)
            unique.append(j)

    print(f"\nTotal unique URLs: {len(unique)}")

    # Enrich with details
    print("\nEnriching job details...")
    enriched = []
    for job in tqdm(unique, desc="Enriching"):
        detail = scrape_emploitic_job_detail(job['url'])

        if detail:
            full_text = f"{detail['title']} {detail['full_text']}"
            title = detail['title']
        else:
            full_text = job['raw_text']
            title = job['raw_text'][:100]

        techs = detect_technologies(full_text)
        level = extract_level(full_text)
        experience = extract_experience(full_text)
        location = extract_location(full_text)
        remote = extract_remote(full_text)
        company = extract_company_from_url(job['url'])

        enriched.append({
            'url': job['url'],
            'title': title,
            'company': company,
            'technologies': ','.join(techs),
            'level': level,
            'experience': experience,
            'location': location,
            'remote': remote,
            'source': 'emploitic',
            'search_query': job.get('search_query', ''),
        })

        time.sleep(REQUEST_DELAY + random.uniform(0, 0.5))

    # Deduplicate by fingerprint
    seen_fps = set()
    final = []
    for j in enriched:
        fp = fingerprint(j['title'], j['company'])
        if fp not in seen_fps:
            seen_fps.add(fp)
            final.append(j)

    # Save
    fieldnames = [
        'url', 'title', 'company', 'technologies', 'level',
        'experience', 'location', 'remote', 'source', 'search_query',
    ]

    with open('data/jobs.csv', 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(final)

    print(f"\nSaved {len(final)} unique jobs to data/jobs.csv")

    # Quick stats
    from collections import Counter
    all_techs = []
    for j in final:
        all_techs.extend([t.strip() for t in j['technologies'].split(',') if t.strip()])

    print("\n=== Quick Stats ===")
    print(f"Total jobs: {len(final)}")
    print(f"\nTechnology frequency:")
    for tech, count in Counter(all_techs).most_common(20):
        print(f"  {tech}: {count}")

    print(f"\nLevel distribution:")
    for level, count in Counter(j['level'] for j in final).most_common():
        print(f"  {level}: {count}")

    print(f"\nLocation distribution:")
    for loc, count in Counter(j['location'] for j in final if j['location']).most_common(10):
        print(f"  {loc}: {count}")

    print(f"\nRemote distribution:")
    for r, count in Counter(j['remote'] for j in final).most_common():
        print(f"  {r or 'not specified'}: {count}")

    return final


if __name__ == '__main__':
    run_scraper()
