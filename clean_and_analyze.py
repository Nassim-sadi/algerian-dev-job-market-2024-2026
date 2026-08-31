"""
Clean, normalize, and analyze the scraped Algerian job market data.
Reads data/jobs_all.csv -> writes data/jobs_clean.csv + prints analysis.
"""
import csv
import re
from collections import Counter, defaultdict
from datetime import datetime

INPUT = 'data/jobs_all.csv'
OUTPUT = 'data/jobs_clean.csv'

# ============================================================
# 1. NON-DEV JOB FILTER
# ============================================================

# Titles that are NOT software development roles
NON_DEV_TITLE_PATTERNS = [
    r'marchandiseur',
    r'charpente',
    r'metallique',
    r'soudeur',
    r'conducteur',
    r'stacker',
    r'charg[eé]\s*(de\s*)?production',
    r'charg[eé]\s*(de\s*)?documentation',
    r'assistante?\s*éditoriale',
    r'assistant\.?e?\s*éditorial',
    r'copywriter',
    r'redaction.*cahiers',
    r'commercial(?!.*informaticien)',
    r'chiff[ée]\s*d\'affaires',
    r'genie\s*civil',
    r'maintenance\s*(industriel|m[eé]canique)',
    r'electricit[eé]\s*industrielle',
    r'travaux\s*publics',
    r'g[eé]nie\s*climatique',
    r'performance\s*industrielle',
    r'telecommunication(?!.*informatique)',
    r'logistics',
    r'geophysique',
    r'dpo\b',
    r'data\s*protection',
    r'coordinateur(?!.*dev)',
    r'formateur\s*(?!dev)',
    r'pedagogique',
    r'indemnisations',
    r'graphiste',
    r'infographe',
    r'ui/ux\s*designer',
    r'branding',
    r'growth\s*marketing',
    r'growth\s*hacker',
    r'marketing\s*specialist',
    r'strat[eè]ge\s*marketing',
    r'performance\s*marketing',
    r'community\s*manager',
    r'charg[eé]\s*(e?\s*)?du?\s*marketing',
    r'commercial\s*terrain',
    r'charg[eé]\s*de\s*partenariat',
    r'recruteur',
    r'talent\s*acquisition',
    r'account\s*manager',
    r'responsable\s*commercial',
    r'responsable\s*p[eé]dagogique',
    r'charg[eé]\s*(e?\s*)?de\s*prd',
    r'charg[eé]\s*(e?\s*)?de\s*contenu',
    r'formateur\s*devops',
]

# Must contain at least one of these to be considered a dev job
DEV_TITLE_KEYWORDS = [
    r'd[eé]veloppeur',
    r'developer',
    r'ing[eé]nieur.*(?:logiciel|d[eé]veloppement|informatique|devops|data|ia|sre|backend|frontend|full.?stack|applicatif|syst[eè]me|cloud|s[eé]curit)',
    r'engineer',
    r'programmeur',
    r'technicien.*(?:d[eé]veloppement|logiciel|info)',
    r'architecte',
    r'tech\s*lead',
    r'cto',
    r'dsi',
    r'responsable\s*(?:it|technique|delivery|projet)',
    r'data\s*(?:analyst|scientist|engineer)',
    r'bi\b',
    r'business\s*intelligence',
    r'admin.*(?:syst[eè]me|devops|oracle|base)',
    r'consultant.*(?:odoo|sap|dev)',
    r'testeur',
    r'qa\s',
    r'informaticien\s*(?:help|support|applicatif)',
    r'help\s*desk',
    r'product\s*owner',
    r'product\s*customer',
    r'ventilateur',
    r'erp\b',
    r'developpement\s*web',
    r'int[eé]grateur',
    r'presales?\s*engineer',
    r'ing[eé]nieur.*pos',
    r'ing[eé]nieur.*crm',
    r'ing[eé]nieur.*bi\b',
    r'ing[eé]nieur.*erp',
    r'ing[eé]nieur.*data',
    r'ing[eé]nieur.*ia',
    r'ing[eé]nieur.*réseau',
    r'ing[eé]nieur.*plateforme',
    r'billing.*business',
    r'vas\s*operations',
    r'charging\s*(?:business|system)',
    r'esb\s*&',
    r'cloud\s*(?:systems?|ing[eé]nierie)',
    r'unix.*(?:backup|storage)',
    r'database',
    r'developpeur\s*bi',
    r'ingenieur\s*devops',
    r'ai\s*engineer',
    r'ai\s*developer',
    r'specialiste\s*web',
    r'ing[eé]nieur.*(?:si|applicatif)',
    r'chef\s*de\s*d[eé]partement',
]


def is_dev_job(row):
    title = row.get('title', '').strip().lower()
    query = row.get('search_query', '').strip().lower()
    source = row.get('source', '')
    techs = row.get('technologies', '').strip()

    if not title:
        return False

    # Emploitic: reject if title matches non-dev patterns
    if source == 'emploitic':
        for pat in NON_DEV_TITLE_PATTERNS:
            if re.search(pat, title, re.IGNORECASE):
                return False

        # For emploitic, also check: does title or techs have dev content?
        has_dev_title = any(re.search(kw, title, re.IGNORECASE) for kw in DEV_TITLE_KEYWORDS)
        has_techs = bool(techs.strip())
        if not has_dev_title and not has_techs:
            return False

    # Trustme: all IT jobs are relevant (curated platform)
    return True


# ============================================================
# 2. LEVEL NORMALIZATION
# ============================================================

def normalize_level(level):
    l = level.strip().lower()
    if l in ('senior', 'sénior', 's\xe9nior', 'confirmé', 'confirm\xe9'):
        if l.startswith('confirm'):
            return 'mid'
        return 'senior'
    if l in ('junior', 'débutant - stagiaire', 'débutant', 'debutant'):
        return 'junior'
    if l in ('mid', 'intermédiaire'):
        return 'mid'
    if l in ('expert',):
        return 'expert'
    return 'unknown'


# ============================================================
# 3. TECHNOLOGY NORMALIZATION
# ============================================================

# Map raw tech names -> canonical name. Case-insensitive matching.
TECH_ALIASES = {
    # Frameworks
    'react': 'React', 'react.js': 'React', 'reactjs': 'React',
    'create react app': 'React',
    'vue': 'Vue', 'vue.js': 'Vue', 'vuejs': 'Vue',
    'angular': 'Angular',
    'node': 'Node.js', 'node.js': 'Node.js', 'nodejs': 'Node.js',
    'express': 'Node.js', 'nestjs': 'NestJS',
    'laravel': 'Laravel',
    'django': 'Django', 'fastapi': 'FastAPI',
    'spring': 'Spring Boot', 'spring boot': 'Spring Boot', 'spring framework': 'Spring Boot',
    'wordpress': 'WordPress', 'woocommerce': 'WordPress',
    'flutter': 'Flutter', 'dart': 'Dart',
    'odoo': 'Odoo',
    'svelte': 'Svelte', 'sveltekit': 'Svelte',
    'tailwind css': 'Tailwind', 'tailwind': 'Tailwind',
    'rxjs': 'RxJS',
    'ionic': 'Ionic',
    'electron': 'Electron',
    'react native': 'React Native',
    'android sdk': 'Android', 'android os': 'Android',
    'swift': 'Swift', 'kotlin': 'Kotlin',
    'elixir': 'Elixir',
    'rust': 'Rust', 'go': 'Go', 'c': 'C', 'c++': 'C++',
    'ruby': 'Ruby', 'play': 'Ruby Play',
    'blazor': 'Blazor',
    'lwc': 'Salesforce LWC', 'apex': 'Salesforce Apex', 'fsc': 'Salesforce',
    'salesforce': 'Salesforce',
    'sap': 'SAP', 'tibco': 'TIBCO', 'mulesoft': 'MuleSoft',
    'microsoft .net': '.NET', '.net': '.NET', 'asp.net': '.NET', 'c#': '.NET',
    'microsoft sql server': 'SQL Server',
    'microsoft sharepoint': 'SharePoint', 'microsoft power platform': 'Power Platform',
    'microsoft azure': 'Azure',
    'android sdk': 'Android',
    'jsf': 'Java EE', 'ejb': 'Java EE', 'jpa': 'Java EE', 'jbatch': 'Java EE', 'jaas': 'Java EE',
    'mvc': 'MVC',

    # Languages
    'python': 'Python', 'php': 'PHP', 'java': 'Java',
    'javascript': 'JavaScript', 'typescript': 'TypeScript',
    'html': 'HTML', 'html5': 'HTML', 'css': 'CSS', 'xml': 'XML',

    # Data / AI
    'numpy': 'NumPy', 'pandas': 'Pandas', 'pyspark': 'PySpark',
    'tensorflow': 'TensorFlow', 'pytorch': 'PyTorch',
    'llm': 'LLM', 'langchain': 'LangChain',
    'machine learning': 'ML', 'deep learning': 'DL',
    'data mining': 'Data Mining',
    'airflow': 'Airflow', 'hadoop': 'Hadoop',
    'apache spark': 'Spark', 'spark': 'Spark',
    'tableau': 'Tableau', 'metabase': 'Metabase',
    'power bi': 'Power BI', 'dax': 'Power BI',
    'google analytics': 'Google Analytics', 'google tag manager': 'GTM',

    # DevOps / Infra
    'docker': 'Docker', 'kubernetes': 'Kubernetes', 'k8s': 'Kubernetes',
    'jenkins': 'Jenkins', 'gitlab ci': 'GitLab CI', 'github': 'GitHub',
    'git': 'Git', 'gitlab': 'GitLab',
    'ansible': 'Ansible', 'terraform': 'Terraform',
    'aws': 'AWS', 'amazon web services': 'AWS',
    'azure': 'Azure', 'google cloud platform': 'GCP', 'gcp': 'GCP',
    'nginx': 'NGINX', 'traefik': 'Traefik',
    'zabbix': 'Zabbix', 'nagios': 'Nagios', 'grafana': 'Grafana',
    'prometheus': 'Prometheus',
    'bash': 'Bash', 'powershell': 'PowerShell',
    'linux': 'Linux', 'debian': 'Linux', 'ubuntu': 'Linux', 'centos': 'Linux',
    'red hat': 'RHEL', 'red hat openshift': 'OpenShift',
    'freebsd': 'FreeBSD', 'unix': 'Unix',
    'vmware': 'VMware', 'vmware vsphere': 'VMware',
    'fortigate': 'FortiGate', 'sophos': 'Sophos',
    'openvpn': 'VPN', 'wireguard': 'VPN', 'vpn': 'VPN',
    'ldap': 'LDAP', 'kerberos': 'Kerberos', 'freeipa': 'FreeIPA',
    'cloudflare': 'Cloudflare',
    'artifactory': 'Artifactory', 'nexus': 'Nexus',

    # DBs
    'mysql': 'MySQL', 'postgresql': 'PostgreSQL', 'postgres': 'PostgreSQL',
    'mongodb': 'MongoDB', 'redis': 'Redis', 'oracle': 'Oracle',
    'sqlite': 'SQLite', 'sql': 'SQL', 'mariadb': 'MariaDB',
    'firebase': 'Firebase',

    # Protocols / Misc
    'rest api': 'REST API', 'restful': 'REST API', 'soap': 'SOAP',
    'graphql': 'GraphQL', 'grpc': 'gRPC',
    'oauth2': 'OAuth2', 'oauth': 'OAuth2', 'auth0': 'Auth0',
    'jwt': 'JWT',
    'docker': 'Docker',
    'agile': 'Agile', 'scrum': 'Scrum', 'jira': 'Jira',
    'trello': 'Trello', 'postman': 'Postman',
    'figma': 'Figma', 'adobe xd': 'Adobe XD',
    'adobe photoshop': 'Photoshop', 'adobe illustrator': 'Illustrator',
    'canva': 'Canva',
    'ms office': 'Office', 'office 365': 'Office 365',
    'microsoft excel': 'Excel',
    'erp': 'ERP', 'crm': 'CRM',
    'etl': 'ETL', 'bi': 'Power BI',

    # Non-tech (to filter out)
    'simple': None, 'mode': None, 'flux': None, 'base de données': None,
    'security': None, 'tcp/ip': None, 'tcp': None,
    'conception': None, 'scripting': None,
    'gestion de projets': None, 'project manager': None,
    'gestion des projets': None, 'gestion de projet': None,
    'user stories': None, 'itil 4': None, 'referenitel cmmi': None,
    'cmmi': None,
    'facebook business manager': None,
    'creativity': None,
    'claude': None,  # AI tool, not a tech stack
    'linkedin': None,
    'google sheets': None,
    'dpkg-buildpackage': None, 'buildroot': None, 'apt-mirror': None,
    'debian gnu/linux': None, 'apt-mirror': None,
    'visualvm': None, 'soapui': None, 'jmeter': None,
    'groovy': None, 'github': 'GitHub',
    'ab testing': None, 'a/b testing': None,
    'wireframe': None, 'maquettage': None,
    'data extraction': None, 'data cleaning': None, 'data labelling': None,
    'deep learning': 'DL', 'machine learning': 'ML',
    'data mining': 'Data Mining',
    'reflexion': None, 'rigueur': None, 'autonomie': None,
    'esb': None, 'mulesoft': 'MuleSoft',
}


def normalize_techs(raw_techs_str):
    if not raw_techs_str or not raw_techs_str.strip():
        return []
    raw_list = [t.strip() for t in raw_techs_str.split(',') if t.strip()]
    normalized = set()
    for t in raw_list:
        canonical = TECH_ALIASES.get(t.lower())
        if canonical is None and t.lower() in TECH_ALIASES:
            continue  # explicitly filtered
        elif canonical:
            normalized.add(canonical)
        else:
            # Keep original if no alias found, but only if it looks like a real tech
            if len(t) > 1 and len(t) < 30 and not any(x in t.lower() for x in [
                'groupe', 'sarl', 'spa', 'eurl', 'algérie', 'alger', 'oran',
                'email', 'gmail', 'cv', 'telephone',
            ]):
                normalized.add(t)
    return sorted(normalized)


# ============================================================
# 4. YEAR EXTRACTION
# ============================================================

def extract_year(row):
    # Try published_at first
    pub = row.get('published_at', '')
    if pub:
        try:
            dt = datetime.fromisoformat(pub.replace('Z', '+00:00'))
            return dt.year
        except:
            pass

    # Try experience field for rough signal (not reliable for posting date)
    return None


# ============================================================
# 5. MAIN CLEAN + ANALYZE
# ============================================================

def main():
    with open(INPUT, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        raw = list(reader)

    print(f"Raw jobs loaded: {len(raw)}")

    # --- Filter ---
    clean = [r for r in raw if is_dev_job(r)]
    print(f"After filtering non-dev jobs: {len(clean)}  (removed {len(raw) - len(clean)})")

    # Show what was removed
    removed = [r for r in raw if not is_dev_job(r)]
    print(f"\nRemoved titles (sample):")
    for r in removed[:25]:
        print(f"  [{r['source']:10s}] {r['title'][:70]}")

    # --- Normalize levels ---
    for r in clean:
        r['level_norm'] = normalize_level(r['level'])

    # --- Normalize technologies ---
    for r in clean:
        r['techs_norm'] = normalize_techs(r['technologies'])

    # --- Extract year ---
    for r in clean:
        r['year'] = extract_year(r)

    # --- Write clean CSV ---
    fieldnames = [
        'url', 'title', 'company', 'level_norm', 'location', 'remote',
        'source', 'search_query', 'contract', 'year', 'published_at',
        'techs_raw', 'techs_norm',
    ]
    with open(OUTPUT, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction='ignore')
        writer.writeheader()
        for r in clean:
            writer.writerow({**r, 'techs_raw': r['technologies'], 'techs_norm': '|'.join(r['techs_norm'])})

    print(f"\nClean data written to {OUTPUT}")

    # ============================================================
    # ANALYSIS
    # ============================================================

    print("\n" + "=" * 70)
    print("ANALYSIS: ALGERIAN DEVELOPER JOB MARKET")
    print(f"Dataset: {len(clean)} dev jobs (from {len(raw)} total)")
    print("Sources: Trustme.work + Emploitic.com")
    print("Period: Aug 2024 – Aug 2026")
    print("=" * 70)

    # --- Level distribution ---
    print("\n" + "-" * 50)
    print("1. LEVEL DISTRIBUTION (all dev jobs)")
    print("-" * 50)
    levels = Counter(r['level_norm'] for r in clean)
    total = len(clean)
    for lvl in ['junior', 'mid', 'senior', 'expert', 'unknown']:
        count = levels.get(lvl, 0)
        pct = count / total * 100 if total else 0
        bar = '█' * int(pct / 2)
        print(f"  {lvl:10s}: {count:3d} ({pct:5.1f}%) {bar}")

    # --- By source ---
    print("\n" + "-" * 50)
    print("2. LEVEL BY SOURCE")
    print("-" * 50)
    for src in ['trustme', 'emploitic']:
        subset = [r for r in clean if r['source'] == src]
        src_levels = Counter(r['level_norm'] for r in subset)
        print(f"\n  {src} ({len(subset)} jobs):")
        for lvl in ['junior', 'mid', 'senior', 'expert', 'unknown']:
            count = src_levels.get(lvl, 0)
            pct = count / len(subset) * 100 if subset else 0
            print(f"    {lvl:10s}: {count:3d} ({pct:5.1f}%)")

    # --- Technology frequency ---
    print("\n" + "-" * 50)
    print("3. TECHNOLOGY FREQUENCY (normalized)")
    print("-" * 50)
    all_techs = []
    for r in clean:
        all_techs.extend(r['techs_norm'])
    tech_counts = Counter(all_techs)
    for tech, count in tech_counts.most_common(30):
        pct = count / total * 100
        bar = '█' * int(pct / 2)
        print(f"  {tech:20s}: {count:3d} ({pct:5.1f}%) {bar}")

    # --- Junior demand by stack ---
    print("\n" + "-" * 50)
    print("4. JUNIOR DEMAND BY TECHNOLOGY")
    print("-" * 50)
    junior_jobs = [r for r in clean if r['level_norm'] == 'junior']
    mid_jobs = [r for r in clean if r['level_norm'] == 'mid']
    senior_jobs = [r for r in clean if r['level_norm'] == 'senior']

    print(f"\n  Junior jobs: {len(junior_jobs)}  |  Mid: {len(mid_jobs)}  |  Senior: {len(senior_jobs)}")

    # For each key tech, show junior/mid/senior breakdown
    key_techs = ['React', 'Vue', 'Angular', 'Laravel', 'PHP', 'Python', 'Java',
                 'Flutter', 'WordPress', 'Odoo', '.NET', 'Node.js', 'TypeScript',
                 'Docker', 'Kubernetes', 'Spring Boot', 'Django', 'FastAPI']

    print(f"\n  {'Tech':15s} | {'Total':>5s} | {'Junior':>8s} | {'Mid':>8s} | {'Senior':>8s} | {'J%':>5s} | {'M%':>5s} | {'S%':>5s}")
    print(f"  {'-'*15}-+-{'-'*5}-+-{'-'*8}-+-{'-'*8}-+-{'-'*8}-+-{'-'*5}-+-{'-'*5}-+-{'-'*5}")

    for tech in key_techs:
        total_tech = [r for r in clean if tech in r['techs_norm']]
        j = sum(1 for r in total_tech if r['level_norm'] == 'junior')
        m = sum(1 for r in total_tech if r['level_norm'] == 'mid')
        s = sum(1 for r in total_tech if r['level_norm'] == 'senior')
        n = len(total_tech)
        if n == 0:
            continue
        jp = j / n * 100
        mp = m / n * 100
        sp = s / n * 100
        print(f"  {tech:15s} | {n:5d} | {j:5d} {jp:4.0f}% | {m:5d} {mp:4.0f}% | {s:5d} {sp:4.0f}% |")

    # --- Year trends (Trustme only, has dates) ---
    print("\n" + "-" * 50)
    print("5. YEAR-OVER-YEAR TRENDS (Trustme, has published_at)")
    print("-" * 50)
    trustme_jobs = [r for r in clean if r['source'] == 'trustme']
    by_year = defaultdict(list)
    for r in trustme_jobs:
        y = r.get('year')
        if y:
            by_year[y].append(r)

    for year in sorted(by_year.keys()):
        jobs = by_year[year]
        levels_y = Counter(r['level_norm'] for r in jobs)
        all_techs_y = []
        for r in jobs:
            all_techs_y.extend(r['techs_norm'])
        top_techs = Counter(all_techs_y).most_common(10)

        print(f"\n  {year}: {len(jobs)} jobs")
        print(f"    Levels: {dict(levels_y)}")
        print(f"    Top techs: {', '.join(f'{t}({c})' for t, c in top_techs)}")

    # --- Location distribution ---
    print("\n" + "-" * 50)
    print("6. LOCATION DISTRIBUTION")
    print("-" * 50)
    locations = Counter()
    for r in clean:
        loc = r['location'].strip() if r['location'] else ''
        if not loc:
            loc = 'Non-spécifié'
        locations[loc] += 1
    for loc, count in locations.most_common(15):
        pct = count / total * 100
        print(f"  {loc:25s}: {count:3d} ({pct:5.1f}%)")

    # --- Remote distribution ---
    print("\n" + "-" * 50)
    print("7. REMOTE AVAILABILITY")
    print("-" * 50)
    remotes = Counter()
    for r in clean:
        rem = r['remote'].strip() if r['remote'] else 'non-spécifié'
        if rem == 'full_time':
            rem = 'full remote'
        elif rem == 'partial':
            rem = 'hybrid'
        elif rem == 'never':
            rem = 'on-site'
        remotes[rem] += 1
    for rem, count in remotes.most_common():
        pct = count / total * 100
        print(f"  {rem:20s}: {count:3d} ({pct:5.1f}%)")

    # --- Junior + specific stack combos ---
    print("\n" + "-" * 50)
    print("8. YOUR STACK: Vue / WordPress / Flutter — Reality Check")
    print("-" * 50)
    your_stack = {
        'Vue': {'junior': 0, 'mid': 0, 'senior': 0, 'total': 0},
        'WordPress': {'junior': 0, 'mid': 0, 'senior': 0, 'total': 0},
        'Flutter': {'junior': 0, 'mid': 0, 'senior': 0, 'total': 0},
    }
    for r in clean:
        for stack in your_stack:
            if stack in r['techs_norm']:
                lvl = r['level_norm']
                your_stack[stack]['total'] += 1
                if lvl in your_stack[stack]:
                    your_stack[stack][lvl] += 1

    for stack, data in your_stack.items():
        n = data['total']
        if n == 0:
            print(f"\n  {stack}: 0 total jobs found")
            continue
        print(f"\n  {stack}: {n} total jobs")
        for lvl in ['junior', 'mid', 'senior']:
            c = data[lvl]
            pct = c / n * 100 if n else 0
            print(f"    {lvl:8s}: {c:3d} ({pct:5.1f}%)")

    # --- Cross-tab: which stacks have the most junior openings? ---
    print("\n" + "-" * 50)
    print("9. STACKS WITH MOST JUNIOR OPENINGS")
    print("-" * 50)
    tech_junior = defaultdict(lambda: {'junior': 0, 'mid': 0, 'senior': 0, 'total': 0})
    for r in clean:
        lvl = r['level_norm']
        for tech in r['techs_norm']:
            tech_junior[tech]['total'] += 1
            if lvl in tech_junior[tech]:
                tech_junior[tech][lvl] += 1

    # Sort by junior count descending
    sorted_by_junior = sorted(tech_junior.items(), key=lambda x: x[1]['junior'], reverse=True)
    print(f"\n  {'Tech':20s} | {'Total':>5s} | {'Junior':>6s} | {'J%':>5s}")
    print(f"  {'-'*20}-+-{'-'*5}-+-{'-'*6}-+-{'-'*5}")
    for tech, data in sorted_by_junior[:20]:
        j = data['junior']
        n = data['total']
        jp = j / n * 100 if n else 0
        print(f"  {tech:20s} | {n:5d} | {j:6d} | {jp:4.1f}%")

    print("\n" + "=" * 70)
    print("ANALYSIS COMPLETE")
    print("=" * 70)


if __name__ == '__main__':
    main()
