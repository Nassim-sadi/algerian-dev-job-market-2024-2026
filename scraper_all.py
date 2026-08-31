"""
Algerian Developer Job Market Scraper - Combined Sources
Scrapes: Trustme.work + Emploitic.com + JobSpy (LinkedIn/Indeed)
"""
import requests
import csv
import re
import time
import random
import hashlib
import json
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
    if any(w in t for w in ['senior', 'lead', 'principal', 'architect', 'expert', 'expérimenté', 'sénior']):
        return 'senior'
    elif any(w in t for w in ['confirmé', 'intermédiaire', '3+ ans', '3 ans', '5+ ans', '5 ans', '6 à 10']):
        return 'mid'
    elif any(w in t for w in ['junior', 'entry', 'débutant', '0-2', '1-2 ans', 'stagiaire', 'intern', 'jeune diplômé', 'débutant']):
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
        'tiaret': 'Tiaret', 'bouira': 'Bouira',
    }
    for key, val in cities.items():
        if key in t and val:
            return val
    return ''


def extract_remote(text):
    t = text.lower()
    if any(w in t for w in ['remote', 'télétravail', 'distanciel', 'from home', 'à distance']):
        return 'remote'
    elif any(w in t for w in ['hybrid', 'hybride', 'remote_partial']):
        return 'hybrid'
    return ''


def fingerprint(title, company):
    raw = f"{title.lower().strip()}|{company.lower().strip()}"
    return hashlib.md5(raw.encode()).hexdigest()


# ============================================================
# TRUSTME WORK SCRAPER
# ============================================================

def scrape_trustme():
    """Scrape trustme.work from __NEXT_DATA__ JSON."""
    print("\n" + "=" * 60)
    print("SCRAPING TRUSTME.WORK")
    print("=" * 60)

    resp = fetch('https://www.trustme.work/')
    if not resp:
        print("Failed to fetch trustme.work")
        return []

    soup = BeautifulSoup(resp.text, 'lxml')
    next_data = soup.select_one('script#__NEXT_DATA__')
    if not next_data:
        print("No __NEXT_DATA__ found")
        return []

    data = json.loads(next_data.string)
    pp = data['props']['pageProps']
    offers_data = pp.get('offers', {})
    offers = offers_data.get('data', [])
    included = offers_data.get('included', {})

    # Build lookup tables
    tech_map = {}
    if isinstance(included, dict):
        for tid, tdata in included.get('technologies', {}).items():
            tech_map[tid] = tdata.get('label', '')

    levels_map = {}
    for lvl in pp.get('levels', []):
        levels_map[str(lvl['id'])] = lvl['label']

    jobs_map = {}
    for jid, jdata in pp.get('jobs', {}).items():
        jobs_map[str(jid)] = jdata.get('label', '')

    contract_map = {}
    for ct in pp.get('contractTypes', []):
        contract_map[str(ct['id'])] = ct['label']

    # Parse HTML for company names (not in JSON)
    # The HTML has patterns: h2 > title, h2 > company, h2 > location
    h2s = soup.select('h2')
    h2_texts = [h.get_text(strip=True) for h in h2s]

    jobs = []
    idx = 0
    for offer in offers:
        label = offer.get('label', '')
        remote = offer.get('remote', '')
        published = offer.get('published_at', '')
        level_id = str(offer.get('level_id', ''))
        level = levels_map.get(level_id, '')

        # Resolve technologies
        tech_ids = [t.get('id', '') for t in offer.get('technologies', [])]
        tech_names = [tech_map.get(tid, '') for tid in tech_ids if tid in tech_map]

        # Resolve job category
        job_ref = offer.get('job', {})
        job_id = str(job_ref.get('id', ''))
        job_category = jobs_map.get(job_id, '')

        # Resolve contract
        contract_ref = offer.get('contract_type', {})
        contract_id = str(contract_ref.get('id', ''))
        contract = contract_map.get(contract_id, '')

        # Try to get company from HTML (groups of 3: title, company, location)
        company = ''
        location = ''
        # The HTML pattern is repeating h2s in groups
        # Find this offer's position in the h2 list
        for i, ht in enumerate(h2_texts):
            if ht == label and i + 1 < len(h2_texts):
                company = h2_texts[i + 1]
                if i + 2 < len(h2_texts):
                    loc_raw = h2_texts[i + 2]
                    # Clean location (remove #remote tags)
                    location = re.sub(r'#\w+', '', loc_raw).strip()
                break

        full_text = f"{label} {company} {location} {' '.join(tech_names)}"

        jobs.append({
            'url': f'https://www.trustme.work/',
            'title': label,
            'company': company,
            'technologies': ','.join([t for t in tech_names if t]),
            'level': level.lower() if level else '',
            'experience': '',
            'location': location,
            'remote': remote,
            'source': 'trustme',
            'search_query': job_category,
            'contract': contract,
            'published_at': published,
        })

    print(f"Scraped {len(jobs)} jobs from trustme.work")
    return jobs


# ============================================================
# EMPLOITIC SCRAPER
# ============================================================

def scrape_emploitic_page(url):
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
            jobs.append({'url': full_url, 'raw_text': text})
    has_more = len(links) >= 15
    return jobs, has_more


def scrape_emploitic_full(query, max_pages=5):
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
    resp = fetch(url)
    if not resp:
        return None
    soup = BeautifulSoup(resp.text, 'lxml')
    text = soup.get_text(' ', strip=True)
    title = ''
    h1 = soup.select_one('h1')
    if h1:
        title = h1.get_text(strip=True)
    return {'title': title, 'full_text': text[:5000]}


def scrape_emploitic():
    print("\n" + "=" * 60)
    print("SCRAPING EMPLOITIC.COM")
    print("=" * 60)

    search_terms = [
        'laravel', 'react', 'vue', 'angular', 'flutter', 'nextjs',
        'symfony', 'django', 'fastapi', 'nestJS',
        'php', 'python', 'java', 'javascript', 'typescript', 'csharp', 'dotnet',
        'wordpress', 'odoo', 'shopify',
        'fullstack', 'full-stack', 'backend', 'frontend', 'mobile',
        'web', 'devops', 'data', 'ia',
        'developpeur', 'informaticien', 'ingenieur',
    ]

    all_raw = []
    for term in tqdm(search_terms, desc="Emploitic"):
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

    print(f"Unique URLs: {len(unique)}")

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
        company = ''
        if '/entreprises/' in job['url']:
            parts = job['url'].split('/entreprises/')
            if len(parts) > 1:
                company = parts[1].split('/')[0].replace('-', ' ').title()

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
            'contract': '',
            'published_at': '',
        })
        time.sleep(REQUEST_DELAY + random.uniform(0, 0.5))

    print(f"Enriched {len(enriched)} jobs from emploitic")
    return enriched


# ============================================================
# LINKEDIN SCRAPER (public guest API, no login)
# ============================================================

LINKEDIN_HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
    'Accept-Language': 'en-US,en;q=0.9',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
}


def parse_linkedin_job_cards(html):
    """Parse job cards from LinkedIn guest search HTML."""
    soup = BeautifulSoup(html, 'lxml')
    jobs = []
    for li in soup.select('li'):
        title_el = li.select_one('div a span')
        company_el = li.select_one('h4 a')
        location_el = li.select_one('span.job-search-card__location')
        time_el = li.select_one('time')
        link_el = li.select_one('a')

        title = title_el.get_text(strip=True) if title_el else ''
        company = company_el.get_text(strip=True) if company_el else ''
        location = location_el.get_text(strip=True) if location_el else ''
        posted = time_el.get('datetime', '') if time_el else ''
        url = link_el.get('href', '').split('?')[0] if link_el else ''

        if title:
            jobs.append({
                'title': title,
                'company': company,
                'location': location,
                'posted': posted,
                'url': url,
            })
    return jobs


def fetch_linkedin_job_detail(url):
    """Fetch individual LinkedIn job page and extract description + level."""
    resp = fetch(url)
    if not resp:
        return '', ''
    soup = BeautifulSoup(resp.text, 'lxml')

    # Extract description from the main content area
    desc_el = soup.select_one('div.show-more-less-html__markup')
    description = desc_el.get_text(' ', strip=True) if desc_el else ''

    # Try to extract seniority from job criteria
    level = ''
    for dt in soup.select('dt'):
        if ' seniority' in dt.get_text().lower() or 'niveau' in dt.get_text().lower():
            dd = dt.find_next_sibling('dd')
            if dd:
                level = dd.get_text(strip=True)
                break

    # Also check ld+json for structured data
    for script in soup.select('script[type="application/ld+json"]'):
        try:
            data = json.loads(script.string)
            if isinstance(data, dict):
                if 'occupationalLevel' in data:
                    level = data['occupationalLevel']
                if 'description' in data and not description:
                    description = data['description'][:3000]
        except:
            pass

    return description, level


def scrape_linkedin():
    """Scrape LinkedIn jobs for Algeria using the public guest API."""
    print("\n" + "=" * 60)
    print("SCRAPING LINKEDIN (guest API)")
    print("=" * 60)

    search_terms = [
        'developer', 'developpeur',
        'full stack developer', 'backend developer', 'frontend developer',
        'laravel developer', 'react developer', 'vue developer',
        'flutter developer', 'mobile developer',
        'php developer', 'python developer', 'java developer',
        'wordpress developer', 'odoo developer',
        'devops engineer', 'data engineer', 'data analyst',
        'software engineer', 'ingénieur logiciel',
    ]

    all_jobs = []
    seen_urls = set()

    for term in tqdm(search_terms, desc="LinkedIn"):
        keyword_encoded = term.replace(' ', '%20')
        location_encoded = 'Algeria'
        base_url = f'https://www.linkedin.com/jobs/search?keywords={keyword_encoded}&location={location_encoded}'
        api_url = f'https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search?keywords={keyword_encoded}&location={location_encoded}'

        # Fetch first page
        try:
            resp = requests.get(base_url, headers=LINKEDIN_HEADERS, timeout=TIMEOUT)
            if resp.status_code == 999:
                time.sleep(10)
                continue
            if resp.status_code != 200:
                time.sleep(3)
                continue
        except requests.RequestException:
            time.sleep(3)
            continue

        cards = parse_linkedin_job_cards(resp.text)
        new_count = 0
        for card in cards:
            url = card['url']
            if url and url not in seen_urls:
                seen_urls.add(url)
                all_jobs.append({**card, 'search_query': term})
                new_count += 1

        # Parse total count to know how many pages
        soup = BeautifulSoup(resp.text, 'lxml')
        count_el = soup.select_one('span.job-count')
        total = 0
        if count_el:
            try:
                total = int(count_el.get_text(strip=True).replace(',', '').replace('+', ''))
            except:
                pass

        # Paginate
        pages_needed = min((total // 25) + 1, 4)  # max 4 extra pages = ~125 jobs per term
        for page in range(1, pages_needed + 1):
            time.sleep(2 + random.uniform(0, 1))
            try:
                r = requests.get(f'{api_url}&start={page * 25}', headers=LINKEDIN_HEADERS, timeout=TIMEOUT)
                if r.status_code == 999:
                    break
                if r.status_code != 200:
                    continue
                page_cards = parse_linkedin_job_cards(r.text)
                if not page_cards:
                    break
                for card in page_cards:
                    url = card['url']
                    if url and url not in seen_urls:
                        seen_urls.add(url)
                        all_jobs.append({**card, 'search_query': term})
                        new_count += 1
            except requests.RequestException:
                break

        time.sleep(2 + random.uniform(0, 1))

    print(f"LinkedIn cards scraped: {len(all_jobs)}")

    # Enrich: fetch job details for tech detection + level
    enriched = []
    for job in tqdm(all_jobs, desc="LinkedIn detail"):
        description, level_from_page = fetch_linkedin_job_detail(job['url'])
        full_text = f"{job['title']} {job['company']} {job['location']} {description}"
        techs = detect_technologies(full_text)
        level = extract_level(full_text)
        if not level and level_from_page:
            # Map LinkedIn's level names
            lp = level_from_page.lower()
            if 'senior' in lp or 'lead' in lp or 'executive' in lp:
                level = 'senior'
            elif 'mid' in lp or 'associate' in lp:
                level = 'mid'
            elif 'entry' in lp or 'intern' in lp:
                level = 'junior'
            else:
                level = level_from_page

        location = job['location']
        # If location is generic "Algeria", try to extract city
        if 'algeria' in location.lower() and not any(
            c in location.lower() for c in ['alger', 'oran', 'constantine', 'setif']
        ):
            location = 'Algeria'

        remote = extract_remote(full_text)

        # Parse posted date to ISO
        published = job.get('posted', '')

        enriched.append({
            'url': job['url'],
            'title': job['title'],
            'company': job['company'],
            'technologies': ','.join(techs),
            'level': level,
            'experience': '',
            'location': location,
            'remote': remote,
            'source': 'linkedin',
            'search_query': job.get('search_query', ''),
            'contract': '',
            'published_at': published,
        })
        time.sleep(1.5 + random.uniform(0, 0.5))

    print(f"Enriched {len(enriched)} jobs from LinkedIn")
    return enriched


# ============================================================
# MAIN PIPELINE
# ============================================================

def run_all():
    os.makedirs('data', exist_ok=True)

    all_jobs = []

    # Source 1: Trustme
    trustme_jobs = scrape_trustme()
    all_jobs.extend(trustme_jobs)

    # Source 2: Emploitic
    emploitic_jobs = scrape_emploitic()
    all_jobs.extend(emploitic_jobs)

    # Source 3: LinkedIn (guest API)
    linkedin_jobs = scrape_linkedin()
    all_jobs.extend(linkedin_jobs)

    # Deduplicate across sources
    print("\n" + "=" * 60)
    print("DEDUPLICATION")
    print("=" * 60)
    seen_fps = set()
    final = []
    for j in all_jobs:
        fp = fingerprint(j['title'], j['company'])
        if fp not in seen_fps:
            seen_fps.add(fp)
            final.append(j)

    # Save
    fieldnames = [
        'url', 'title', 'company', 'technologies', 'level',
        'experience', 'location', 'remote', 'source', 'search_query',
        'contract', 'published_at',
    ]

    with open('data/jobs_all.csv', 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction='ignore')
        writer.writeheader()
        writer.writerows(final)

    print(f"\nTotal unique jobs: {len(final)}")
    print(f"  Trustme: {sum(1 for j in final if j['source'] == 'trustme')}")
    print(f"  Emploitic: {sum(1 for j in final if j['source'] == 'emploitic')}")
    print(f"  LinkedIn: {sum(1 for j in final if j['source'] == 'linkedin')}")

    # Quick stats
    from collections import Counter
    all_techs = []
    for j in final:
        all_techs.extend([t.strip() for t in j['technologies'].split(',') if t.strip()])

    print(f"\nTechnology frequency:")
    for tech, count in Counter(all_techs).most_common(20):
        print(f"  {tech}: {count}")

    print(f"\nLevel distribution:")
    for level, count in Counter(j['level'] for j in final).most_common():
        print(f"  {level}: {count}")

    print(f"\nSource distribution:")
    for src, count in Counter(j['source'] for j in final).most_common():
        print(f"  {src}: {count}")

    return final


if __name__ == '__main__':
    run_all()
