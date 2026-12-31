"""Skill taxonomy: canonical names, aliases and families used for partial matching."""
from __future__ import annotations

import re
from functools import lru_cache

# canonical display name -> aliases (lowercase). The canonical name is always an alias too.
SKILLS: dict[str, list[str]] = {
    "Python": ["python3"],
    "Java": [],
    "JavaScript": ["js", "ecmascript", "es6"],
    "TypeScript": ["ts"],
    "C++": ["cpp"],
    "C#": ["csharp"],
    "Go": ["golang"],
    "Rust": [],
    "PHP": [],
    "Kotlin": [],
    "Swift": [],
    "SQL": ["t-sql", "pl/sql", "plsql"],
    "MySQL": [],
    "PostgreSQL": ["postgres"],
    "SQLite": [],
    "MongoDB": ["mongo"],
    "Redis": [],
    "Elasticsearch": [],
    "React": ["react.js", "reactjs"],
    "Angular": ["angularjs"],
    "Vue": ["vue.js", "vuejs"],
    "Next.js": ["nextjs"],
    "Node.js": ["nodejs", "node js", "node"],
    "Express": ["express.js", "expressjs"],
    "Django": [],
    "Flask": [],
    "FastAPI": [],
    "Spring Boot": ["springboot", "spring"],
    "Streamlit": [],
    "HTML": ["html5"],
    "CSS": ["css3"],
    "Tailwind CSS": ["tailwind"],
    "Bootstrap": [],
    "REST API": ["rest apis", "restful api", "restful apis", "rest", "restful"],
    "GraphQL": [],
    "Microservices": ["microservice"],
    "Git": [],
    "GitHub": [],
    "Docker": [],
    "Kubernetes": ["k8s"],
    "CI/CD": ["cicd", "ci cd", "continuous integration"],
    "Jenkins": [],
    "GitHub Actions": [],
    "Terraform": [],
    "Ansible": [],
    "Linux": [],
    "AWS": ["amazon web services"],
    "Azure": [],
    "GCP": ["google cloud"],
    "DevOps": [],
    "Prometheus": [],
    "Grafana": [],
    "Machine Learning": ["ml"],
    "Deep Learning": [],
    "NLP": ["natural language processing"],
    "Computer Vision": [],
    "TensorFlow": [],
    "PyTorch": [],
    "Scikit-learn": ["sklearn", "scikit learn"],
    "Pandas": [],
    "NumPy": [],
    "LLM": ["llms", "large language models", "large language model"],
    "RAG": ["retrieval augmented generation", "retrieval-augmented generation"],
    "LangChain": [],
    "Generative AI": ["genai", "gen ai"],
    "Data Analysis": ["data analytics"],
    "Data Visualization": ["data visualisation"],
    "Power BI": ["powerbi"],
    "Tableau": [],
    "Excel": ["ms excel", "microsoft excel"],
    "Apache Spark": ["spark", "pyspark"],
    "Kafka": ["apache kafka"],
    "Airflow": ["apache airflow"],
    "ETL": [],
    "Agile": [],
    "Scrum": [],
    "JWT": [],
    "OAuth": ["oauth2"],
    "Cybersecurity": ["cyber security", "information security"],
    "Unit Testing": ["unit tests", "pytest", "junit"],
    "Selenium": [],
    "Figma": [],
    "Communication": [],
    "Leadership": [],
}

# Skills in the same family count as a partial match for each other.
FAMILIES: list[set[str]] = [
    {"sql", "mysql", "postgresql", "sqlite"},
    {"react", "angular", "vue", "next.js"},
    {"aws", "azure", "gcp"},
    {"tensorflow", "pytorch", "scikit-learn"},
    {"docker", "kubernetes"},
    {"django", "flask", "fastapi"},
    {"node.js", "express"},
    {"jenkins", "github actions", "ci/cd"},
    {"machine learning", "deep learning"},
    {"java", "spring boot"},
]

_ALIAS_TO_CANON: dict[str, str] = {}
for _canon, _aliases in SKILLS.items():
    _ALIAS_TO_CANON[_canon.lower()] = _canon
    for _a in _aliases:
        _ALIAS_TO_CANON[_a.lower()] = _canon

# Generic words or short aliases that are only trusted inside a skills list, not in free prose.
_WEAK_CANON = {"Go", "Excel", "Communication", "Leadership"}
_WEAK_ALIASES = {"rest", "node", "spring", "spark", "js", "ts", "ml"}


def _pattern(alias: str) -> re.Pattern:
    return re.compile(r"(?<![A-Za-z0-9+#])" + re.escape(alias) + r"(?![A-Za-z0-9+#])", re.IGNORECASE)


@lru_cache(maxsize=1)
def _compiled() -> dict[str, list[tuple[str, re.Pattern]]]:
    out: dict[str, list[tuple[str, re.Pattern]]] = {}
    for canon, aliases in SKILLS.items():
        names = {canon.lower(), *[a.lower() for a in aliases]}
        out[canon] = [(n, _pattern(n)) for n in sorted(names, key=len, reverse=True)]
    return out


def canonical(name: str) -> str:
    """Canonical display name for a skill; unknown skills keep the recruiter's wording."""
    key = re.sub(r"\s+", " ", (name or "").strip()).lower()
    return _ALIAS_TO_CANON.get(key, re.sub(r"\s+", " ", (name or "").strip()))


def key(name: str) -> str:
    return canonical(name).lower()


def find_skills(text: str, skills_context: bool = False) -> list[str]:
    """Taxonomy skills mentioned in text (word-bounded).

    In free prose, weak words such as "go" or "excel" are ignored; inside a skills
    list (skills_context=True) they are accepted. A match that sits inside a longer
    skill's match (for example "js" in "Node.js", "GitHub" in "GitHub Actions") is dropped.
    """
    hits: list[tuple[str, int, int]] = []
    for canon, pats in _compiled().items():
        for alias, pat in pats:
            if not skills_context and (canon in _WEAK_CANON or alias in _WEAK_ALIASES):
                continue
            hits += [(canon, m.start(), m.end()) for m in pat.finditer(text)]
    keep = set()
    for canon, s, e in hits:
        inside_longer = any(c2 != canon and s2 <= s and e <= e2 and (e2 - s2) > (e - s) for c2, s2, e2 in hits)
        if not inside_longer:
            keep.add(canon)
    return sorted(keep, key=str.lower)


def mention_pattern(skill: str) -> re.Pattern:
    """Regex that finds a skill (any alias) in text, including skills outside the taxonomy."""
    canon = canonical(skill)
    names = {canon.lower()}
    if canon in SKILLS:
        names |= {a.lower() for a in SKILLS[canon]}
        names -= _WEAK_ALIASES - {canon.lower()}
    alts = "|".join(re.escape(n) for n in sorted(names, key=len, reverse=True))
    return re.compile(r"(?<![A-Za-z0-9+#])(?:" + alts + r")(?![A-Za-z0-9+#])", re.IGNORECASE)


def same_family(a: str, b: str) -> bool:
    ka, kb = key(a), key(b)
    return ka != kb and any(ka in fam and kb in fam for fam in FAMILIES)
