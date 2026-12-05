"""
Telegram Chat Export Parser — Tech Jobs Occean 🇩🇿
Parses messages.html + messages2.html from Telegram Desktop export.

Output: data/telegram_jobs.csv with columns:
  date, company, job_title, city, remote, contract_type, experience,
  seniority, technologies, source_message_id
"""

import re
import os
import csv
import hashlib
from datetime import datetime
from bs4 import BeautifulSoup
from collections import defaultdict


EXPORT_DIR = os.environ.get("TELEGRAM_EXPORT_DIR", os.path.join("data", "raw"))
OUTPUT_CSV = os.path.join("data", "telegram_jobs.csv")
OUTPUT_RAW = os.path.join("data", "telegram_jobs_raw.csv")


# ── Regex patterns ──────────────────────────────────────────────────────────

RE_JOB_TITLE = re.compile(r"💬\s*Job title:\s*(.+?)(?:<br|$)", re.IGNORECASE)
RE_COMPANY   = re.compile(r"🏢\s*Company:\s*(.+?)(?:<br|$)", re.IGNORECASE)
RE_TECHS     = re.compile(r"👨🏻‍💻\s*Technologies:\s*(.+?)(?:<br|$)", re.IGNORECASE)
RE_LOCATION  = re.compile(r"📍\s*Location:\s*(.+?)(?:<br|$)", re.IGNORECASE)
RE_REMOTE    = re.compile(r"🌐\s*Remote:\s*(.+?)(?:<br|$)", re.IGNORECASE)
RE_SALARY    = re.compile(r"💰\s*Salary:\s*(.+?)(?:<br|$)", re.IGNORECASE)
RE_APPLY     = re.compile(r"🔗\s*Apply(?:\s*URL)?:\s*(.+?)(?:<br|$)", re.IGNORECASE)

# Date from title attribute: title="21.04.2024 17:07:26 UTC+01:00"
RE_DATE_ATTR = re.compile(r'title="(\d{2}\.\d{2}\.\d{4})\s+(\d{2}:\d{2}:\d{2})')

# Message ID from id="message123"
RE_MSG_ID = re.compile(r'id="message(-?\d+)"')


# ── Seniority / experience extraction ────────────────────────────────────────

SENIORITY_KEYWORDS = {
    "junior": "junior",
    "juniores": "junior",
    "débutant": "junior",
    "debutant": "junior",
    " stagiaire": "intern",
    "intern": "intern",
    "internship": "intern",
    "alternance": "intern",
    "confirmé": "mid",
    "confirme": "mid",
    "mid": "mid",
    "intermédiaire": "mid",
    "intermediaire": "mid",
    "senior": "senior",
    "sénior": "senior",
    "lead": "lead",
    "principal": "lead",
    "staff": "lead",
    "architect": "lead",
    "head": "lead",
    "cto": "lead",
    "directeur": "lead",
    "manager": "lead",
    "tech lead": "lead",
}

EXPERIENCE_KEYWORDS = {
    "junior": "0-2 ans",
    "débutant": "0-2 ans",
    "debutant": "0-2 ans",
    "stagiaire": "stage",
    "intern": "stage",
    "internship": "stage",
    "alternance": "stage",
    "confirmé": "2-5 ans",
    "confirme": "2-5 ans",
    "senior": "5+ ans",
    "sénior": "5+ ans",
    "lead": "5+ ans",
    "principal": "8+ ans",
    "staff": "8+ ans",
}


# ── Contract type extraction ────────────────────────────────────────────────

def extract_contract_type(title_raw: str) -> str:
    """Extract contract type from job title or salary field."""
    t = title_raw.lower()
    if "cdi" in t:
        return "CDI"
    if "cdd" in t:
        return "CDD"
    if "freelance" in t or "mission" in t:
        return "Freelance"
    if "internship" in t or "stage" in t or "stagiaire" in t or "alternance" in t:
        return "Stage"
    if "pre-employment" in t or "pre employment" in t:
        return "Pre-employment"
    return "Unknown"


def extract_seniority(title_raw: str) -> str:
    """Extract seniority from job title."""
    t = title_raw.lower()
    for kw, level in SENIORITY_KEYWORDS.items():
        if kw in t:
            return level
    return "unknown"


def extract_experience(title_raw: str) -> str:
    """Extract experience range from job title."""
    t = title_raw.lower()
    for kw, exp in EXPERIENCE_KEYWORDS.items():
        if kw in t:
            return exp
    return "unknown"


# ── Technology normalization ────────────────────────────────────────────────

TECH_NORMALIZE = {
    # Java ecosystem
    "spring": "Spring",
    "spring boot": "Spring",
    "springboot": "Spring",
    "springframework": "Spring",
    "java": "Java",
    "javase": "Java",
    "javaee": "Java",
    "jakarta": "Java",

    # Python ecosystem
    "django": "Python/Django",
    "flask": "Python/Flask",
    "fastapi": "Python/FastAPI",
    "python": "Python",
    "numpy": "Python",
    "pandas": "Python",
    "tensorflow": "Python",
    "pytorch": "Python",
    "keras": "Python",
    "scikit": "Python",
    "matplotlib": "Python",

    # PHP ecosystem
    "laravel": "PHP/Laravel",
    "symfony": "PHP/Symfony",
    "php": "PHP",

    # JS ecosystem
    "react": "React",
    "reactjs": "React",
    "react.js": "React",
    "react native": "React Native",
    "react-native": "React Native",
    "nextjs": "React/Next.js",
    "next.js": "React/Next.js",
    "next": "React/Next.js",
    "vue": "Vue.js",
    "vuejs": "Vue.js",
    "vue.js": "Vue.js",
    "nuxt": "Vue/Nuxt",
    "nuxtjs": "Vue/Nuxt",
    "nuxt.js": "Vue/Nuxt",
    "angular": "Angular",
    "angularjs": "Angular",
    "angular.js": "Angular",
    "node": "Node.js",
    "nodejs": "Node.js",
    "node.js": "Node.js",
    "express": "Node.js",
    "expressjs": "Node.js",
    "typescript": "TypeScript",
    "javascript": "JavaScript",
    "jquery": "jQuery",

    # Mobile
    "flutter": "Flutter",
    "dart": "Flutter",
    "kotlin": "Kotlin",
    "swift": "Swift",
    "swiftui": "Swift",
    "ios": "iOS",
    "android": "Android",
    "xamarin": "Xamarin",
    "ionic": "Ionic",
    "react native": "React Native",

    # Odoo / ERP
    "odoo": "Odoo",
    "odoo framework": "Odoo",
    "erp": "ERP",

    # DevOps / Cloud
    "docker": "Docker",
    "kubernetes": "Kubernetes",
    "k8s": "Kubernetes",
    "aws": "AWS",
    "gcp": "GCP",
    "google cloud": "GCP",
    "azure": "Azure",
    "ci/cd": "CI/CD",
    "cicd": "CI/CD",
    "jenkins": "Jenkins",
    "gitlab ci": "GitLab CI",
    "terraform": "Terraform",
    "ansible": "Ansible",

    # Databases
    "mysql": "MySQL",
    "postgresql": "PostgreSQL",
    "postgres": "PostgreSQL",
    "mongodb": "MongoDB",
    "redis": "Redis",
    "elasticsearch": "Elasticsearch",
    "sql server": "SQL Server",
    "mssql": "SQL Server",
    "oracle": "Oracle DB",
    "sqlite": "SQLite",
    "mariadb": "MariaDB",
    "cassandra": "Cassandra",
    "neo4j": "Neo4j",
    "dynamodb": "DynamoDB",

    # Other backend
    "dotnet": ".NET",
    ".net": ".NET",
    "asp.net": ".NET",
    "aspnet": ".NET",
    "c#": "C#",
    "csharp": "C#",
    "ruby": "Ruby",
    "rails": "Ruby on Rails",
    "ruby on rails": "Ruby on Rails",
    "golang": "Go",
    "go": "Go",
    "rust": "Rust",
    "elixir": "Elixir",

    # Frontend
    "html": "HTML/CSS",
    "html5": "HTML/CSS",
    "css": "HTML/CSS",
    "css3": "HTML/CSS",
    "sass": "SASS/SCSS",
    "scss": "SASS/SCSS",
    "tailwind": "Tailwind CSS",
    "tailwindcss": "Tailwind CSS",
    "bootstrap": "Bootstrap",
    "material ui": "Material UI",
    "mui": "Material UI",

    # Tools
    "git": "Git",
    "github": "GitHub",
    "gitlab": "GitLab",
    "jira": "Jira",
    "confluence": "Confluence",
    "figma": "Figma",
    "sketch": "Sketch",
    "adobe xd": "Adobe XD",
    "photoshop": "Photoshop",

    # AI/ML
    "openai": "OpenAI",
    "gpt": "OpenAI",
    "llm": "LLM",
    "machine learning": "ML",
    "deep learning": "DL",
    "nlp": "NLP",
    "data science": "Data Science",
    "data analyst": "Data Analytics",
    "power bi": "Power BI",
    "tableau": "Tableau",

    # Misc
    "agile": "Agile",
    "scrum": "Scrum",
    "rest": "REST API",
    "rest api": "REST API",
    "graphql": "GraphQL",
    "grpc": "gRPC",
    "websocket": "WebSocket",
    "microservices": "Microservices",
    "linux": "Linux",
    "nginx": "Nginx",
    "apache": "Apache",
}

# Order matters: longer matches first
TECH_SORTED = sorted(TECH_NORMALIZE.keys(), key=len, reverse=True)

# Generic words to EXCLUDE (not technologies)
TECH_EXCLUDE = {
    "simple", "mode", "flux", "security", "base de données", "conception",
    "design", "web", "mobile", "desktop", "fullstack", "full stack",
    "backend", "front end", "front-end", "devops", "solutions", "services",
    "digital", "innovation", "technologies", "framework", "platform",
    "cloud", "api", "saas", "paas", "crm", "erp",
    "sql", "nosql", "mvc", "orm", "oop", "tdd", "bdd",
    "responsive", "cross-browser", "optimization", "performance",
    "debugging", "testing", "deployment", "monitoring",
    "reporting", "analytics", "automation", "integration",
    "architecture", "infrastructure", "pipeline", "workflow",
}


def normalize_technologies(raw_techs: str) -> list[str]:
    """Parse raw technology string into normalized list."""
    if not raw_techs or raw_techs.strip() in ("", "—", "N/A", "n/a"):
        return []

    # Lowercase for matching
    text = raw_techs.lower()

    # Split on common delimiters but preserve multi-word terms
    # Replace <br> and HTML entities
    text = re.sub(r"<br\s*/?>", ",", text)
    text = re.sub(r"&amp;", "&", text)
    text = re.sub(r"&lt;", "<", text)
    text = re.sub(r"&gt;", ">", text)

    found = set()

    # Match known technologies (longest first)
    remaining = text
    for tech_key in TECH_SORTED:
        normalized = TECH_NORMALIZE[tech_key]
        # Use word boundary matching
        pattern = r'(?<![a-z/])' + re.escape(tech_key) + r'(?![a-z])'
        if re.search(pattern, remaining):
            found.add(normalized)

    # Also try comma/semicolon separated tokens
    tokens = re.split(r'[,;/]', text)
    for token in tokens:
        token = token.strip().strip("() ")
        token_lower = token.lower()
        if token_lower in TECH_NORMALIZE:
            found.add(TECH_NORMALIZE[token_lower])

    # Filter out excluded words
    result = sorted(found - TECH_EXCLUDE)
    return result


# ── City normalization ──────────────────────────────────────────────────────

CITY_MAP = {
    # ── Algiers & all neighborhoods → Alger ──
    "alger": "Alger",
    "algiers": "Alger",
    "algier": "Alger",
    "alger, algeria": "Alger",
    "algiers, algeria": "Alger",
    "alger, algérie": "Alger",
    "algérie": "Alger",
    "algerie": "Alger",
    "bab ezzouar": "Alger",
    "bab ezzouar, algiers": "Alger",
    "bab ezzouar, algiers, algeria": "Alger",
    "hydra": "Alger",
    "hydra, algiers, algeria": "Alger",
    "ben aknoun": "Alger",
    "ben aknoun, algiers, algeria": "Alger",
    "dély brahim": "Alger",
    "dely brahim": "Alger",
    "dély brahim, algiers, algeria": "Alger",
    "dely brahim, algiers, algeria": "Alger",
    "el achour": "Alger",
    "el achour, algiers, algeria": "Alger",
    "draria": "Alger",
    "birtouta": "Alger",
    "birtouta, algiers": "Alger",
    "birtouta, algiers, algeria": "Alger",
    "zeralda": "Alger",
    "zéralda": "Alger",
    "chéraga": "Alger",
    "cheraga": "Alger",
    "chéraga, algiers, algeria": "Alger",
    "cheraga, algiers, algeria": "Alger",
    "cheraga, algiers": "Alger",
    "rouiba": "Alger",
    "rouiba, algiers, algeria": "Alger",
    "reghaia": "Alger",
    "hamiz": "Alger",
    "hussein dey": "Alger",
    "hussein dey, algiers, algeria": "Alger",
    "kouba": "Alger",
    "kouba, algiers, algeria": "Alger",
    "bordj el kiffan": "Alger",
    "bordj el kiffan, algiers, algeria": "Alger",
    "bordj el kiffan, algeria": "Alger",
    "el biar": "Alger",
    "el biar, algiers, algeria": "Alger",
    "birkhadem": "Alger",
    "birkhadem, algiers, algeria": "Alger",
    "birkhadem, algeria": "Alger",
    "bir mourad rai": "Alger",
    "bir mourad raïs": "Alger",
    "el harrach": "Alger",
    "el mokrani": "Alger",
    "el mokerri": "Alger",
    "dechira": "Alger",
    "guesba": "Alger",
    "ousseme": "Alger",
    "beni messous": "Alger",
    "aïn benian": "Alger",
    "ain benian": "Alger",
    "bouzareah": "Alger",
    "bouzaréah": "Alger",
    "raoued": "Alger",
    "sidi m'hamed": "Alger",
    "sidi mhamed": "Alger",
    "bab el oued": "Alger",
    "el stockholm": "Alger",
    "sidi fredj": "Alger",
    "mohammadia": "Alger",
    "casbah": "Alger",
    "dar el beida": "Alger",
    "dar el beïda": "Alger",
    "dar el beida, algiers, algeria": "Alger",
    "dar el beïda, algiers, algeria": "Alger",
    "dar el beida, algeria": "Alger",
    "hamma": "Alger",
    "hadjout": "Alger",
    "tipaza": "Alger",
    "ouled fayet": "Alger",
    "sidi m'hamed, algiers, algeria": "Alger",

    # ── Oran & neighborhoods ──
    "oran": "Oran",
    "oran, algeria": "Oran",
    "ain turk": "Oran",
    "ain el turck": "Oran",
    "es senia": "Oran",
    "es sénia": "Oran",
    "bir el djir": "Oran",
    "arzew": "Oran",

    # ── Constantine & neighborhoods ──
    "constantine": "Constantine",
    "constantine, algeria": "Constantine",
    "hamma bouziane": "Constantine",
    "didouche mourad": "Constantine",
    "el khroub": "Constantine",
    "ain smara": "Constantine",
    "ali mendjeli, constantine": "Constantine",

    # ── Other major cities ──
    "annaba": "Annaba",
    "annaba, algeria": "Annaba",
    "setif": "Sétif",
    "sétif": "Sétif",
    "sétif, algeria": "Sétif",
    "setif, algeria": "Sétif",
    "batna": "Batna",
    "batna, algeria": "Batna",
    "tlemcen": "Tlemcen",
    "béjaïa": "Béjaïa",
    "bejaia": "Béjaïa",
    "béjaïa, algeria": "Béjaïa",
    "bejaia, algeria": "Béjaïa",
    "blida": "Blida",
    "blida, algeria": "Blida",
    "tizi ouzou": "Tizi Ouzou",
    "tizi-ouzou": "Tizi Ouzou",
    "tiaret": "Tiaret",
    "ghardaia": "Ghardaia",
    "ghardaïa": "Ghardaia",
    "mostaganem": "Mostaganem",
    "msila": "M'sila",
    "m'sila": "M'sila",
    "biskra": "Biskra",
    "skikda": "Skikda",
    "jijel": "Jijel",
    "sidi bel abbes": "Sidi Bel Abbès",
    "sidi bel-abbès": "Sidi Bel Abbès",
    "boumerdes": "Boumerdès",
    "boumerdès": "Boumerdès",
    "boumerdes, algeria": "Boumerdès",
    "mascara": "Mascara",
    "chlef": "Chlef",
    "médéa": "Médéa",
    "medea": "Médéa",
    "ouargla": "Ouargla",
    "bechar": "Béchar",
    "béchar": "Béchar",
    "bouira": "Bouira",
    "guelma": "Guelma",
    "djelfa": "Djelfa",
    "relizane": "Relizane",
    "relizane, algeria": "Relizane",
    "el oued": "El Oued",
    "ain temouchent": "Aïn Témouchent",
    "el tarf": "El Tarf",
    "tissemsilt": "Tissemsilt",
    "khenchela": "Khenchela",
    "souk ahras": "Souk Ahras",
    "bordj bou arreridj": "Bordj Bou Arréridj",
    "bordj bou arréridj": "Bordj Bou Arréridj",
    "bordj bou arreridj, algeria": "Bordj Bou Arréridj",
    "naâma": "Naâma",
    "naama": "Naâma",
    "m'sila": "M'sila",
    "tiaret": "Tiaret",
    "mila": "Mila",
    "setif": "Sétif",
    "sidi bel abbès": "Sidi Bel Abbès",

    # ── Foreign ──
    "paris, france": "Paris (FR)",
    "paris": "Paris (FR)",
    "france": "France (other)",
    "lyon, france": "Lyon (FR)",
    "lyon": "Lyon (FR)",
    "marseille, france": "Marseille (FR)",
    "tunis, tunisia": "Tunis (TN)",
    "tunisia": "Tunisia (other)",
    "riyadh, saudi arabia": "Riyadh (SA)",
    "saudi arabia": "Saudi Arabia (other)",
    "dubai, uae": "Dubai (UAE)",
    "uae": "UAE (other)",
    "remote": "Remote/Unknown",
    "worldwide": "Remote/Unknown",
    "europe": "Europe (other)",
    "emea": "Europe (other)",
    "canada": "Canada",
    "germany": "Germany",
    "belgium": "Belgium",
    "new york, usa": "New York (US)",
    "usa": "USA (other)",
    "london, uk": "London (UK)",
    "uk": "UK (other)",
}


def normalize_city(raw: str) -> str:
    if not raw:
        return "Unknown"
    city = raw.strip()
    city_lower = city.lower().strip()

    # Direct match
    if city_lower in CITY_MAP:
        return CITY_MAP[city_lower]

    # Try stripping country suffixes and matching again
    for suffix in [", algeria", ", algérie", ", algerie"]:
        if city_lower.endswith(suffix):
            stripped = city_lower[:-len(suffix)].strip()
            if stripped in CITY_MAP:
                return CITY_MAP[stripped]

    # Try matching just the first part before comma
    first_part = city_lower.split(",")[0].strip()
    if first_part in CITY_MAP:
        return CITY_MAP[first_part]

    # If contains "algiers" or "alger" anywhere, it's Alger
    if "alger" in city_lower or "algiers" in city_lower:
        return "Alger"

    # Return title-cased original
    return city.strip().title() if city.strip() else "Unknown"


# ── HTML parsing ────────────────────────────────────────────────────────────

def parse_messages(html_path: str) -> list[dict]:
    """Parse a single HTML file and extract all job postings."""
    print(f"  Parsing {os.path.basename(html_path)}...")

    with open(html_path, "r", encoding="utf-8") as f:
        soup = BeautifulSoup(f.read(), "lxml")

    messages = soup.find_all("div", class_="message")
    print(f"  Found {len(messages)} total message divs")

    jobs = []

    for msg in messages:
        # Get message ID
        msg_id_match = RE_MSG_ID.search(str(msg))
        msg_id = msg_id_match.group(1) if msg_id_match else None

        # Get date from title attribute
        date_div = msg.find("div", class_="date")
        if not date_div:
            continue
        date_match = RE_DATE_ATTR.search(str(date_div))
        if not date_match:
            continue

        date_str = date_match.group(1)  # "21.04.2024"
        time_str = date_match.group(2)  # "17:07:26"

        # Parse date
        try:
            dt = datetime.strptime(f"{date_str} {time_str}", "%d.%m.%Y %H:%M:%S")
        except ValueError:
            continue

        # Get text content
        text_div = msg.find("div", class_="text")
        if not text_div:
            continue

        # Get raw HTML text
        raw_text = str(text_div)

        # Check if this is a job posting (must have Job title)
        if "Job title:" not in raw_text and "job title:" not in raw_text.lower():
            continue

        # Extract fields using regex
        job_title_m = RE_JOB_TITLE.search(raw_text)
        company_m = RE_COMPANY.search(raw_text)
        techs_m = RE_TECHS.search(raw_text)
        location_m = RE_LOCATION.search(raw_text)
        remote_m = RE_REMOTE.search(raw_text)
        salary_m = RE_SALARY.search(raw_text)
        apply_m = RE_APPLY.search(raw_text)

        if not job_title_m or not company_m:
            continue

        job_title_raw = BeautifulSoup(job_title_m.group(1), "lxml").get_text().strip()
        company_raw = BeautifulSoup(company_m.group(1), "lxml").get_text().strip()
        techs_raw = BeautifulSoup(techs_m.group(1), "lxml").get_text().strip() if techs_m else ""
        location_raw = BeautifulSoup(location_m.group(1), "lxml").get_text().strip() if location_m else ""
        remote_raw = BeautifulSoup(remote_m.group(1), "lxml").get_text().strip() if remote_m else ""
        salary_raw = BeautifulSoup(salary_m.group(1), "lxml").get_text().strip() if salary_m else ""
        apply_url = ""
        if apply_m:
            apply_url_m = re.search(r'href="([^"]+)"', apply_m.group(0))
            if apply_url_m:
                apply_url = apply_url_m.group(1)
            else:
                apply_url = BeautifulSoup(apply_m.group(1), "lxml").get_text().strip()

        # Normalize
        city = normalize_city(location_raw)
        seniority = extract_seniority(job_title_raw)
        experience = extract_experience(job_title_raw)
        contract_type = extract_contract_type(job_title_raw)
        techs = normalize_technologies(techs_raw)

        # Remote normalization
        remote_norm = "Unknown"
        r_lower = remote_raw.lower()
        if "✅" in remote_raw or "yes" in r_lower or "remote" in r_lower:
            remote_norm = "Remote"
        elif "❌" in remote_raw or "no" in r_lower:
            remote_norm = "On-site"
        elif "hybrid" in r_lower:
            remote_norm = "Hybrid"
        elif "🤔" in remote_raw:
            remote_norm = "Unknown"

        jobs.append({
            "date": dt.strftime("%Y-%m-%d"),
            "year": dt.year,
            "company": company_raw,
            "job_title": job_title_raw,
            "city": city,
            "remote": remote_norm,
            "contract_type": contract_type,
            "experience": experience,
            "seniority": seniority,
            "technologies": ", ".join(techs),
            "technologies_list": techs,
            "salary": salary_raw,
            "apply_url": apply_url,
            "source_message_id": msg_id,
            "source_file": os.path.basename(html_path),
        })

    print(f"  Extracted {len(jobs)} job postings")
    return jobs


# ── Deduplication ───────────────────────────────────────────────────────────

def compute_fingerprint(company: str, title: str, techs: str) -> str:
    """Create a dedup fingerprint from normalized fields."""
    text = f"{company.lower().strip()}|{title.lower().strip()}|{techs.lower().strip()}"
    # Remove common variations
    text = re.sub(r'\s+', ' ', text)
    text = re.sub(r'[/\\]', '|', text)
    return hashlib.md5(text.encode()).hexdigest()


def deduplicate_jobs(jobs: list[dict]) -> tuple[list[dict], list[dict]]:
    """
    Detect duplicate/repost jobs.
    Returns (deduplicated_jobs, duplicates_removed).

    Strategy:
    - Same company + same title + same techs = duplicate
    - Keep the EARLIEST posting (original), discard reposts
    - If same company+title but different techs/title wording, keep both
    """
    # Group by fingerprint
    groups = defaultdict(list)
    for job in jobs:
        fp = compute_fingerprint(job["company"], job["job_title"], job["technologies"])
        groups[fp].append(job)

    deduped = []
    duplicates = []

    for fp, group in groups.items():
        if len(group) == 1:
            deduped.append(group[0])
        else:
            # Sort by date ascending — keep earliest (original)
            group.sort(key=lambda x: x["date"])
            original = group[0]
            reposts = group[1:]

            original["is_original"] = True
            original["repost_count"] = len(reposts)
            deduped.append(original)

            for r in reposts:
                r["is_original"] = False
                r["duplicate_of_date"] = original["date"]
                duplicates.append(r)

    deduped.sort(key=lambda x: x["date"])
    return deduped, duplicates


# ── Analyses ────────────────────────────────────────────────────────────────

def analysis_junior_by_year(jobs: list[dict]):
    """Junior opportunities by year × technology (the key analysis)."""
    print("\n" + "=" * 80)
    print("ANALYSIS 1: JUNIOR OPPORTUNITIES BY YEAR × TECHNOLOGY")
    print("=" * 80)

    # Key techs to track
    key_techs = ["Java", "Python", "PHP/Laravel", "PHP", "React", "Vue.js",
                 "Flutter", "Angular", "Node.js", "Odoo", "TypeScript",
                 "Python/Django", "React Native", "Swift", "Kotlin",
                 "Spring", ".NET", "Go", "Rust"]

    years = sorted(set(j["year"] for j in jobs))

    # Count junior jobs per year per tech
    data = {}
    for tech in key_techs:
        data[tech] = {}
        for year in years:
            count = sum(
                1 for j in jobs
                if j["year"] == year
                and j["seniority"] == "junior"
                and tech in j.get("technologies_list", [])
            )
            data[tech][year] = count

    # Print table
    header = f"{'Technology':<18}" + "".join(f"  {y}" for y in years) + "  TOTAL"
    print(f"\n{header}")
    print("-" * len(header))

    for tech in key_techs:
        row = f"{tech:<18}"
        total = 0
        for year in years:
            c = data[tech][year]
            total += c
            row += f"  {c:>4}"
        row += f"  {total:>5}"
        print(row)

    # Also show ALL seniority levels for context
    print("\n\nALL LEVELS BREAKDOWN:")
    print(f"{'Technology':<18}" + "".join(f"  {y}" for y in years) + "  TOTAL")
    print("-" * len(header))

    for tech in key_techs:
        for level in ["junior", "mid", "senior", "lead", "intern", "unknown"]:
            row = f"  {level:<16}"
            total = 0
            for year in years:
                count = sum(
                    1 for j in jobs
                    if j["year"] == year
                    and j["seniority"] == level
                    and tech in j.get("technologies_list", [])
                )
                total += count
                row += f"  {count:>4}"
            row += f"  {total:>5}"
            if total > 0:
                print(row)
        print()


def analysis_contract_types(jobs: list[dict]):
    """Contract type breakdown."""
    print("\n" + "=" * 80)
    print("ANALYSIS 2: CONTRACT TYPE BREAKDOWN")
    print("=" * 80)

    years = sorted(set(j["year"] for j in jobs))

    # Overall
    from collections import Counter
    contract_counts = Counter(j["contract_type"] for j in jobs)
    print("\nOverall:")
    for ct, count in contract_counts.most_common():
        pct = count / len(jobs) * 100
        print(f"  {ct:<15} {count:>5}  ({pct:.1f}%)")

    # By year
    print("\nBy Year:")
    header = f"{'Contract':<15}" + "".join(f"  {y}" for y in years) + "  TOTAL"
    print(header)
    print("-" * len(header))

    for ct in ["CDI", "CDD", "Freelance", "Stage", "Pre-employment", "Unknown"]:
        row = f"{ct:<15}"
        total = 0
        for year in years:
            count = sum(1 for j in jobs if j["contract_type"] == ct and j["year"] == year)
            total += count
            row += f"  {count:>4}"
        row += f"  {total:>5}"
        if total > 0:
            print(row)

    # By technology
    print("\nBy Technology (key stacks):")
    key_techs = ["Java", "Python", "PHP", "React", "Flutter", "Vue.js", "Odoo"]
    header = f"{'Tech':<12}" + "".join(f"  {ct}" for ct in ["CDI", "CDD", "Freelance", "Stage", "Unknown"])
    print(header)
    print("-" * len(header))

    for tech in key_techs:
        row = f"{tech:<12}"
        for ct in ["CDI", "CDD", "Freelance", "Stage", "Unknown"]:
            count = sum(
                1 for j in jobs
                if j["contract_type"] == ct
                and tech in j.get("technologies_list", [])
            )
            row += f"  {count:>4}"
        print(row)


def analysis_company_recurrence(jobs: list[dict]):
    """Companies that repeatedly hire for the same stack."""
    print("\n" + "=" * 80)
    print("ANALYSIS 3: COMPANY RECURRENCE (Repeated Hiring by Stack)")
    print("=" * 80)

    # Group by company + primary tech
    company_tech = defaultdict(list)
    for j in jobs:
        for tech in j.get("technologies_list", []):
            company_tech[(j["company"], tech)].append(j)

    # Filter: companies with 2+ postings for same tech across different dates
    recurring = []
    for (company, tech), postings in company_tech.items():
        dates = sorted(set(p["date"] for p in postings))
        if len(dates) >= 2:
            years = sorted(set(p["year"] for p in postings))
            seniorities = sorted(set(p["seniority"] for p in postings))
            recurring.append({
                "company": company,
                "tech": tech,
                "count": len(postings),
                "dates": dates,
                "years": years,
                "seniorities": seniorities,
            })

    # Sort by count descending
    recurring.sort(key=lambda x: (-x["count"], x["company"]))

    print(f"\nFound {len(recurring)} company-tech pairs with 2+ postings across different dates\n")

    # Show top 50
    for i, r in enumerate(recurring[:50], 1):
        date_range = f"{r['dates'][0]} to {r['dates'][-1]}"
        years_str = ", ".join(str(y) for y in r["years"])
        levels_str = ", ".join(r["seniorities"])
        line = f"  {i:>3}. [{r['count']:>2}x] {r['company']:<35} | {r['tech']:<15} | {years_str} | {levels_str}"
        print(line.encode('ascii', 'replace').decode())

    # Summary: companies that hire Java/Python/PHP repeatedly
    print("\n\nTOP RECURRING COMPANIES BY STACK:")
    for stack in ["Java", "Python", "PHP/Laravel", "PHP", "React", "Flutter", "Vue.js", "Odoo"]:
        stack_companies = [r for r in recurring if r["tech"] == stack]
        if stack_companies:
            print(f"\n  {stack}:")
            for r in stack_companies[:10]:
                date_range = f"{r['dates'][0]} to {r['dates'][-1]}"
                print(f"    {r['company']:<35} | {r['count']:>2}x | {date_range} | {', '.join(r['seniorities'])}".encode('ascii', 'replace').decode())


# ── Main ────────────────────────────────────────────────────────────────────

def main():
    os.makedirs("data", exist_ok=True)

    # Parse both HTML files
    all_jobs = []
    for fname in ["messages.html", "messages2.html"]:
        fpath = os.path.join(EXPORT_DIR, fname)
        if os.path.exists(fpath):
            jobs = parse_messages(fpath)
            all_jobs.extend(jobs)

    print(f"\nTotal raw jobs extracted: {len(all_jobs)}")

    if not all_jobs:
        raise SystemExit(
            f"No messages found in {EXPORT_DIR!r}. "
            "Place messages.html + messages2.html there or set TELEGRAM_EXPORT_DIR."
        )

    # Write raw (before dedup)
    with open(OUTPUT_RAW, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "date", "company", "job_title", "city", "remote",
            "contract_type", "experience", "seniority", "technologies",
            "salary", "apply_url", "source_message_id", "source_file"
        ])
        writer.writeheader()
        for j in all_jobs:
            row = {k: j[k] for k in writer.fieldnames}
            writer.writerow(row)
    print(f"Raw CSV: {OUTPUT_RAW}")

    # Deduplicate
    deduped, duplicates = deduplicate_jobs(all_jobs)
    print(f"After dedup: {len(deduped)} unique jobs ({len(duplicates)} duplicates removed)")

    # Write deduplicated
    with open(OUTPUT_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "date", "company", "job_title", "city", "remote",
            "contract_type", "experience", "seniority", "technologies",
            "salary", "apply_url", "source_message_id", "source_file"
        ])
        writer.writeheader()
        for j in deduped:
            row = {k: j.get(k, "") for k in writer.fieldnames}
            writer.writerow(row)
    print(f"Clean CSV: {OUTPUT_CSV}")

    # Run analyses
    analysis_junior_by_year(deduped)
    analysis_contract_types(deduped)
    analysis_company_recurrence(deduped)

    # Summary stats
    print("\n" + "=" * 80)
    print("SUMMARY STATS")
    print("=" * 80)
    print(f"  Total raw messages:     {len(all_jobs)}")
    print(f"  After dedup:            {len(deduped)}")
    print(f"  Duplicates removed:     {len(duplicates)}")
    print(f"  Date range:             {all_jobs[0]['date']} to {all_jobs[-1]['date']}")
    print(f"  Companies:              {len(set(j['company'] for j in deduped))}")
    print(f"  Cities:                 {len(set(j['city'] for j in deduped))}")

    from collections import Counter
    seniority_counts = Counter(j["seniority"] for j in deduped)
    print(f"\n  Seniority distribution:")
    for s, c in seniority_counts.most_common():
        print(f"    {s:<12} {c:>5}  ({c/len(deduped)*100:.1f}%)")

    year_counts = Counter(j["year"] for j in deduped)
    print(f"\n  Posts by year:")
    for y in sorted(year_counts.keys()):
        print(f"    {y}: {year_counts[y]}")


if __name__ == "__main__":
    main()
