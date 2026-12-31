"""Synthetic resume generator.

Instead of a fixed hand-written dataset, resumes are generated from random pools with a seed.
Each generated resume carries its own ground truth, so the parser, scorer and retrieval can be
checked automatically against facts that are known by construction.

Everything produced here is labelled as demo (synthetic) data in the app.
"""
from __future__ import annotations

import io
import random
import textwrap
from dataclasses import dataclass, field
from datetime import date

FIRST = ["Aarav", "Ananya", "Rohan", "Isha", "Kabir", "Meera", "Vihaan", "Diya", "Arjun", "Saanvi", "Nikhil", "Priya",
         "Rahul", "Neha", "Karan", "Tanvi", "Aditya", "Riya", "Siddharth", "Pooja", "Harsh", "Sneha", "Manav", "Kriti",
         "Dev", "Nisha", "Yash", "Aditi", "Varun", "Simran"]
LAST = ["Sharma", "Verma", "Gupta", "Mehta", "Iyer", "Nair", "Reddy", "Singh", "Kapoor", "Malhotra", "Joshi", "Bansal",
        "Chopra", "Arora", "Bhatia", "Khanna", "Sethi", "Tandon", "Menon", "Pillai", "Saxena", "Ahuja", "Rao", "Das"]
COMPANY_STEM = ["Northwind", "Bluepeak", "Kestrel", "Lumen", "Vertex", "Orchid", "Granite", "Helix", "Meridian", "Cobalt",
                "Zenith", "Aster", "Harbor", "Quanta", "Pinnacle", "Sable"]
COMPANY_SUFFIX = ["Technologies Pvt Ltd", "Solutions Ltd", "Systems Pvt Ltd", "Labs Pvt Ltd", "Software Services"]
COMPANY_PLAIN = ["Infosys", "Wipro", "Zomato", "Paytm", "Airports Authority of India", "Bharat Electronics Limited", "Freshworks"]
COLLEGES = ["Guru Gobind Singh Indraprastha University", "Delhi Technological University", "Netaji Subhas University of Technology",
            "Manipal Institute of Technology", "Vellore Institute of Technology", "Pune Institute of Computer Technology"]
BRANCHES = ["Computer Science", "Information Technology", "Electronics and Communication", "Artificial Intelligence and Data Science"]
HACKATHON_ORGS = ["Smart India Hackathon", "Google Developer Student Club", "MLH Local Hack", "IEEE Student Chapter", "Devfolio Build Week"]
PROJECT_WORDS_A = ["Orion", "Atlas", "Nimbus", "Falcon", "Quartz", "Zephyr", "Cinder", "Marlin", "Onyx", "Ember", "Sierra", "Tundra"]
PROJECT_WORDS_B = ["Ledger", "Tracker", "Planner", "Scout", "Pulse", "Vault", "Radar", "Bridge", "Studio", "Desk", "Forge", "Lens"]
PROJECT_KINDS = ["inventory system", "chat assistant", "analytics dashboard", "booking platform", "document classifier",
                 "monitoring service", "recommendation engine", "expense manager"]

ARCHETYPES = {
    "fullstack": {
        "title": "Full Stack Engineer", "department": "Engineering", "location": "Hybrid, Delhi NCR",
        "required": ["Python", "JavaScript", "SQL", "React", "REST API"],
        "preferred": ["Docker", "Git", "PostgreSQL"],
        "pool": ["Python", "JavaScript", "TypeScript", "SQL", "React", "Node.js", "Express", "REST API", "Docker", "Git",
                 "PostgreSQL", "MongoDB", "HTML", "CSS", "Flask", "Django", "AWS"],
        "min_exp": 2.0,
        "description": "Build and maintain web applications end to end. You will design REST APIs, work with relational data "
                       "and ship responsive interfaces in React. Experience with containers and version control is expected.",
    },
    "ml": {
        "title": "Machine Learning Engineer", "department": "AI Lab", "location": "Remote",
        "required": ["Python", "Machine Learning", "Scikit-learn", "SQL", "Pandas"],
        "preferred": ["PyTorch", "NLP", "Git"],
        "pool": ["Python", "Machine Learning", "Deep Learning", "Scikit-learn", "TensorFlow", "PyTorch", "Pandas", "NumPy",
                 "NLP", "SQL", "Git", "Docker", "LLM", "RAG", "Data Analysis", "FastAPI"],
        "min_exp": 1.0,
        "description": "Train, evaluate and deploy machine learning models for text and tabular data. You will prepare datasets, "
                       "compare model families and measure results honestly. Familiarity with deep learning frameworks is a plus.",
    },
    "devops": {
        "title": "DevOps Engineer", "department": "Platform", "location": "On-site, Gurugram",
        "required": ["Linux", "Docker", "Kubernetes", "CI/CD", "AWS"],
        "preferred": ["Terraform", "Prometheus", "Python"],
        "pool": ["Linux", "Docker", "Kubernetes", "CI/CD", "Jenkins", "GitHub Actions", "AWS", "Azure", "Terraform", "Ansible",
                 "Prometheus", "Grafana", "Python", "Git"],
        "min_exp": 3.0,
        "description": "Own the build and release pipeline and keep services reliable. You will automate infrastructure, "
                       "manage container clusters and set up monitoring and alerting for production workloads.",
    },
}

DB_SKILLS = ["PostgreSQL", "MySQL", "MongoDB", "SQLite", "Redis"]
CLOUDS = ["AWS", "Azure", "GCP"]
MONTH_NAMES = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


@dataclass
class Truth:
    name: str
    email: str
    phone: str
    skills: set
    experience_years: float | None
    companies: list
    facts: list = field(default_factory=list)  # (question, expected substring)
    archetype: str = ""


def _fmt(idx: int) -> str:
    return f"{MONTH_NAMES[idx % 12]} {idx // 12}"


def _truth_years(spans: list[tuple[int, int]]) -> float | None:
    if not spans:
        return None
    months = set()
    for s, e in spans:
        months.update(range(s, e + 1))
    return round(len(months) / 12, 1)


def generate_resume(rng: random.Random, archetype: str, used_emails: set, today: date) -> tuple[str, Truth]:
    arch = ARCHETYPES[archetype]
    while True:
        first, last = rng.choice(FIRST), rng.choice(LAST)
        email = f"{first.lower()}.{last.lower()}{rng.randint(10, 99)}@example.com"
        if email not in used_emails:
            used_emails.add(email)
            break
    name = f"{first} {last}"
    digits = rng.choice("6789") + "".join(rng.choice("0123456789") for _ in range(9))
    phone = f"+91 {digits[:5]} {digits[5:]}"

    pool = list(dict.fromkeys(arch["pool"]))
    k = rng.randint(max(4, len(pool) // 3), max(5, int(len(pool) * 0.8)))
    skills = rng.sample(pool, k)

    now_idx = today.year * 12 + today.month - 1
    n_roles = rng.choice([0, 0, 1, 2, 3])
    spans, role_blocks, companies = [], [], []
    cursor = now_idx - rng.randint(1, 6)
    for r in range(n_roles):
        dur = rng.randint(6, 30)
        end = cursor
        start = end - dur + 1
        cursor = start - rng.randint(2, 8)
        use_present = r == 0 and rng.random() < 0.3
        if use_present:
            end = now_idx
        spans.append((start, end))
        company = rng.choice(COMPANY_PLAIN) if rng.random() < 0.3 else f"{rng.choice(COMPANY_STEM)} {rng.choice(COMPANY_SUFFIX)}"
        companies.append(company)
        role = rng.choice(["Software Engineer", "Developer", "Software Engineer Intern", "Associate Engineer", "Analyst",
                           "Machine Learning Intern", "Backend Intern", "Data Analyst Trainee"])
        if "Machine Learning" in role and "Machine Learning" not in skills:
            skills.append("Machine Learning")  # the role title itself mentions the skill, so it is part of the truth
        used = rng.sample(skills, min(3, len(skills)))
        role_blocks.append((role, company, f"{_fmt(start)} - {'Present' if use_present else _fmt(end)}", used))

    dated_years = _truth_years(spans)
    stated = None
    if spans and rng.random() < 0.5:
        stated = float(max(1, round(dated_years)))
    exp_truth = stated if stated is not None else dated_years

    college = rng.choice(COLLEGES)
    y0 = rng.randint(2017, 2022)
    facts = []
    heading_upper = rng.random() < 0.5
    H = (lambda s: s.upper()) if heading_upper else (lambda s: s.title() + ":" if rng.random() < 0.5 else s.title())

    lines = [name.upper() if rng.random() < 0.3 else name, f"{email} | {phone} | Delhi, India", ""]
    lines += [H("summary")]
    summ = f"Early-career engineer with a focus on {rng.choice(skills)} and {rng.choice(skills)}."
    if stated is not None:
        summ = f"Engineer with {int(stated)} years of experience building and shipping software. " + summ
    lines += [summ, ""]
    lines += [H("skills")]
    half = len(skills) // 2
    lines += [f"Core: {', '.join(skills[:half])}", f"Tools: {', '.join(skills[half:])}", ""]
    if role_blocks:
        lines += [H(rng.choice(["experience", "work experience", "internships", "work experience and internships"]))]
        for role, company, dates, used in role_blocks:
            fmt = rng.randrange(5)
            head = {
                0: [f"{role} at {company}", dates],
                1: [f"{role} | {company} | {dates}"],
                2: [f"{company} - {role}", dates],
                3: [f"{role}, {company} ({dates})"],
                4: [f"{company}, Delhi | {role}", dates],
            }[fmt]
            lines += head + [f"- Delivered features using {', '.join(used)} across the team backlog.", ""]
    lines += [H("education")]
    lines += [f"B.Tech in {rng.choice(BRANCHES)}, {college}, {y0} - {y0 + 4}", ""]
    facts.append(("Which college did the candidate attend for the B.Tech degree?", college))

    lines += [H("projects")]
    for _ in range(2):
        pname = f"{rng.choice(PROJECT_WORDS_A)} {rng.choice(PROJECT_WORDS_B)}"
        db, cloud = rng.choice(DB_SKILLS), rng.choice(CLOUDS)
        kind = rng.choice(PROJECT_KINDS)
        lines += [pname, f"- Built a {kind} named {pname} that stores records in {db} and is deployed on {cloud}.", ""]
        if db.lower() not in {s.lower() for s in skills}:
            skills.append(db)
        if cloud.lower() not in {s.lower() for s in skills}:
            skills.append(cloud)
        facts.append((f"Which database does the {pname} {kind} use?", db))
        facts.append((f"Where is the {pname} {kind} deployed?", cloud))
    org = rng.choice(HACKATHON_ORGS)
    year = rng.randint(2022, 2025)
    lines += [H("achievements"), f"- Won first place at the {org} in {year} for a working prototype.", ""]
    facts.append(("Where did the candidate win first place?", org))
    if companies:
        facts.append(("Which company did the candidate work at?", companies[0]))

    truth_skills = {s for s in skills}
    # Skills named only in project text still count as mentioned in the resume.
    return "\n".join(lines), Truth(name, email, phone, truth_skills, exp_truth, companies, facts, archetype)


def render_txt(text: str) -> bytes:
    return text.encode("utf-8")


def render_docx(text: str) -> bytes:
    import docx

    d = docx.Document()
    for ln in text.splitlines():
        d.add_paragraph(ln)
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def render_pdf(text: str) -> bytes:
    try:
        import pymupdf
    except ImportError:  # pragma: no cover
        import fitz as pymupdf
    doc = pymupdf.open()
    wrapped = []
    for ln in text.splitlines():
        wrapped += textwrap.wrap(ln, 95) or [""]
    per_page = 58
    for i in range(0, len(wrapped), per_page):
        page = doc.new_page()
        y = 54
        for ln in wrapped[i:i + per_page]:
            page.insert_text((50, y), ln, fontsize=10)
            y += 13
    data = doc.tobytes()
    doc.close()
    return data


def make_documents(n: int, seed: int = 7, today: date | None = None, kinds=("txt", "docx", "pdf"),
                   archetypes=None) -> list[tuple[str, bytes, Truth, str]]:
    """Return (file_name, bytes, truth, plain_text) for n generated resumes."""
    today = today or date.today()
    rng = random.Random(seed)
    used: set = set()
    keys = list(archetypes or ARCHETYPES.keys())
    out = []
    for i in range(n):
        arch = keys[i % len(keys)]
        text, truth = generate_resume(rng, arch, used, today)
        kind = kinds[i % len(kinds)]
        data = {"txt": render_txt, "docx": render_docx, "pdf": render_pdf}[kind](text)
        fname = f"{truth.name.replace(' ', '_')}_Resume.{kind}"
        out.append((fname, data, truth, text))
    return out


def load_demo(orchestrator, n: int = 9, seed: int | None = None) -> dict:
    """Create synthetic jobs and resumes and push them through the real screening pipeline."""
    seed = seed if seed is not None else random.randint(1, 10_000)
    job_ids = []
    for arch in ARCHETYPES.values():
        jid, errs = orchestrator.create_job({
            "title": arch["title"], "department": arch["department"], "location": arch["location"],
            "description": arch["description"], "required_skills": arch["required"],
            "preferred_skills": arch["preferred"], "min_experience": arch["min_exp"],
        }, is_demo=True)
        if errs:
            raise RuntimeError("; ".join(errs))
        job_ids.append(jid)
    saved, skipped = 0, 0
    for fname, data, _truth, _ in make_documents(n, seed):
        draft = orchestrator.screen_file(fname, data)
        if draft["status"] != "review_required":
            skipped += 1
            continue
        res = orchestrator.save_screened(draft, draft["profile"], data, job_ids, is_demo=True)
        saved += 1 if res["ok"] else 0
        skipped += 0 if res["ok"] else 1
    return {"jobs": len(job_ids), "candidates": saved, "skipped": skipped, "seed": seed}
