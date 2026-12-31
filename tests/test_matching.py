"""Property checks for scoring. Cases are generated, not hand-written."""
import random

from services import matching

JOB = {"required_skills": ["Python", "SQL", "Docker", "React"], "preferred_skills": ["Git", "AWS"], "min_experience": 3}
POOL = ["Python", "SQL", "Docker", "React", "Git", "AWS", "MySQL", "Vue", "Linux", "Go"]


def cand(skills, exp=3.0):
    return {"name": "A", "email": "a@x.com", "phone": "9" * 10, "skills": skills, "education": ["B.Tech"],
            "experience_years": exp, "experience_source": "stated in resume"}


def test_full_coverage_scores_one_on_each_skill_component():
    r = matching.score_candidate(cand(["Python", "SQL", "Docker", "React", "Git", "AWS"]), JOB, "x" * 300)
    assert r["required_coverage"] == 1.0 and r["preferred_coverage"] == 1.0
    assert r["total"] == 1.0 and r["review_needed"] is False


def test_removing_a_skill_never_raises_the_score():
    rng = random.Random(5)
    for _ in range(200):
        skills = rng.sample(POOL, rng.randint(1, len(POOL)))
        base = matching.score_candidate(cand(skills), JOB, "x" * 300)["total"]
        reduced = [s for s in skills if s != rng.choice(skills)]
        assert matching.score_candidate(cand(reduced), JOB, "x" * 300)["total"] <= base + 1e-9


def test_scores_stay_in_range_and_effective_weights_sum_to_one():
    rng = random.Random(9)
    for _ in range(200):
        c = cand(rng.sample(POOL, rng.randint(0, 8)), rng.choice([None, 0, 1.5, 4, 12]))
        r = matching.score_candidate(c, JOB, "")
        assert 0 <= r["total"] <= 1 and 0 <= r["job_fit"] <= 1
        assert abs(sum(x["effective_weight"] for x in r["components"]) - 1) < 1e-3


def test_unknown_experience_is_excluded_not_scored_as_zero():
    known = matching.score_candidate(cand(["Python", "SQL", "Docker", "React"], exp=0.0), JOB, "x" * 300)
    unknown = matching.score_candidate(cand(["Python", "SQL", "Docker", "React"], exp=None), JOB, "x" * 300)
    exp = next(c for c in unknown["components"] if c["key"] == "experience")
    assert exp["score"] is None and exp["effective_weight"] == 0
    assert unknown["total"] > known["total"]
    assert unknown["review_needed"] and any("Experience" in x for x in unknown["review_reasons"])


def test_related_skill_gets_partial_credit_between_missing_and_matched():
    job = {"required_skills": ["PostgreSQL"], "preferred_skills": [], "min_experience": 0}
    full = matching.score_candidate(cand(["PostgreSQL"]), job, "x" * 300)["required_coverage"]
    part = matching.score_candidate(cand(["MySQL"]), job, "x" * 300)["required_coverage"]
    none = matching.score_candidate(cand(["Go"]), job, "x" * 300)["required_coverage"]
    assert full == 1.0 and part == 0.5 and none == 0.0


def test_score_is_job_specific():
    c = cand(["Python", "SQL"])
    job_a = {"required_skills": ["Python", "SQL"], "preferred_skills": [], "min_experience": 0}
    job_b = {"required_skills": ["Kubernetes", "Terraform"], "preferred_skills": [], "min_experience": 0}
    assert matching.score_candidate(c, job_a, "x" * 300)["total"] > matching.score_candidate(c, job_b, "x" * 300)["total"]


def test_custom_skill_outside_taxonomy_is_found_in_resume_text():
    job = {"required_skills": ["Zebra Design"], "preferred_skills": [], "min_experience": 0}
    hit = matching.score_candidate(cand([]), job, "Led zebra design reviews for two years. " * 5)
    miss = matching.score_candidate(cand([]), job, "Nothing relevant here at all. " * 10)
    assert hit["required_coverage"] == 1.0 and miss["required_coverage"] == 0.0


def test_incomplete_profile_is_flagged_never_rejected():
    r = matching.score_candidate({"name": "", "skills": [], "experience_years": None}, JOB, "")
    assert r["review_needed"] and r["total"] >= 0
    assert "decision support" in r["explanation"]


def test_weights_are_configurable_and_normalised():
    w = matching.normalise_weights({"required_skills": 9, "experience": 1, "preferred_skills": 0, "completeness": 0})
    assert abs(sum(w.values()) - 1) < 1e-9 and w["required_skills"] == 0.9
