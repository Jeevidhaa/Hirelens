"""Check the parser against ground truth that the generator knows by construction."""
from datetime import date

from services import demo, extraction, parsing

TODAY = date(2026, 11, 4)


def test_parser_recovers_generated_ground_truth():
    docs = demo.make_documents(150, seed=2026, today=TODAY)
    stats = {"name": 0, "email": 0, "phone": 0, "skills": 0, "exp": 0, "company": 0}
    for fname, data, truth, _ in docs:
        ex = extraction.extract(fname, data)
        p = parsing.parse_resume(ex.text, today=TODAY)
        stats["name"] += p["name"].lower() == truth.name.lower()
        stats["email"] += p["email"] == truth.email
        stats["phone"] += p["phone"].replace(" ", "") == truth.phone.replace(" ", "")
        stats["skills"] += set(p["skills"]) == truth.skills
        if truth.experience_years is None:
            stats["exp"] += p["experience_years"] is None
        else:
            stats["exp"] += p["experience_years"] is not None and abs(p["experience_years"] - truth.experience_years) < 0.06
        stats["company"] += all(c in p["organizations"] for c in truth.companies)
    n = len(docs)
    for field, hits in stats.items():
        assert hits == n, f"{field}: {hits}/{n}"


def test_unknown_stays_unknown():
    p = parsing.parse_resume("Some text without any contact details or dates. " * 4)
    assert p["email"] == "" and p["phone"] == "" and p["experience_years"] is None
    assert "email" in p["unknown_fields"] and "experience_years" in p["unknown_fields"]


def test_education_dates_are_not_counted_as_work_experience():
    text = "Asha Rao\na@example.com\n\nEDUCATION\nB.Tech Computer Science, DTU, 2018 - 2022\n\nSKILLS\nPython\n"
    assert parsing.parse_resume(text, today=TODAY)["experience_years"] is None


def test_overlapping_roles_are_not_double_counted():
    block = "Dev at Acme Ltd\nJan 2020 - Dec 2021\nLead at Beta Ltd\nJun 2021 - Dec 2022\n"
    assert parsing.experience_from_dates(block, today=TODAY) == 3.0


INTERNSHIP_LAYOUTS = {
    "pipe_line": "INTERNSHIPS\nSoftware Engineer Intern | HCL Technologies | Apr 2026 - Jul 2026\n- Built an agent prototype\n",
    "role_comma_org_then_dates": "Experience\nMachine Learning Intern, Airports Authority of India, Delhi\nJan 2026 - Feb 2026\n",
    "intern_at_with_brackets": "Work Experience\nIntern at Zomato (June 2024 - Aug 2024)\n",
    "org_dash_role": "Internships\nPaytm - Backend Intern\nMay 2023 - Jul 2023\n",
    "em_dash_and_trainee": "Work Experience and Internships\nHCL Technologies \u2014 Software Intern\nApr 2026 \u2013 Jul 2026\nXYZ Pvt Ltd | Data Analyst Trainee | 2024 - 2025\n",
}
EXPECTED_ORGS = {"pipe_line": ["HCL Technologies"], "role_comma_org_then_dates": ["Airports Authority of India"],
                 "intern_at_with_brackets": ["Zomato"], "org_dash_role": ["Paytm"],
                 "em_dash_and_trainee": ["HCL Technologies", "XYZ Pvt Ltd"]}


def test_internships_in_common_layouts_are_listed():
    for name, body in INTERNSHIP_LAYOUTS.items():
        profile = parsing.parse_resume("Asha Rao\nasha@example.com\n\n" + body, today=TODAY)
        assert profile["organizations"] == EXPECTED_ORGS[name], (name, profile["experience_entries"])
        assert all(e["dates"] for e in profile["experience_entries"]), name


def test_description_lines_do_not_become_fake_jobs():
    text = "Asha Rao\nasha@example.com\n\nExperience\nSoftware Intern at Acme Pvt Ltd | Jan 2025 - Mar 2025\nWorked with the engineer team on APIs and testing\nSupported the senior developer during releases\n"
    assert parsing.parse_resume(text, today=TODAY)["organizations"] == ["Acme Pvt Ltd"]
