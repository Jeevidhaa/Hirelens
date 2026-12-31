"""Retrieval questions are generated from ground truth planted in generated resumes."""
from datetime import date

from tests.helpers import ingest, make_job
from services import demo, retrieval

TODAY = date(2026, 11, 4)


def _setup(orch, n=12):
    job = make_job(orch)
    out = []
    for fname, data, truth, _ in demo.make_documents(n, seed=77, today=TODAY):
        res = ingest(orch, fname, data, [job])
        out.append((res["candidate_id"], truth))
    return job, out


def test_each_question_type_finds_the_planted_fact_in_top_two(orch):
    _, cands = _setup(orch, 24)
    kinds = {"college": 0, "database": 0, "deployed": 0, "hackathon": 0, "company": 0}
    for cid, truth in cands:
        for question, expected in truth.facts:
            hits = retrieval.retrieve(orch.repo, candidate_id=cid, query=question, k=2)
            assert any(expected in h["text"] for h in hits), (question, expected, [h["text"][:80] for h in hits])
            key = ("college" if "college" in question else "database" if "database" in question else
                   "deployed" if "deployed" in question else "hackathon" if "first place" in question else "company")
            kinds[key] += 1
    assert all(v >= 5 for v in kinds.values()), kinds


def test_results_never_leak_other_candidates(orch):
    _, cands = _setup(orch, 8)
    allowed = {}
    for cid, _t in cands:
        allowed[cid] = {c["id"] for c in orch.repo.get_chunks(doc_type="resume", candidate_id=cid)}
    for cid, truth in cands:
        for question, _ in truth.facts:
            for h in retrieval.retrieve(orch.repo, candidate_id=cid, query=question, k=5):
                assert h["id"] in allowed[cid] and h["candidate_id"] == cid


def test_chunks_carry_metadata(orch):
    _, cands = _setup(orch, 3)
    chunks = orch.repo.get_chunks(doc_type="resume", candidate_id=cands[0][0])
    assert chunks and all(c["resume_id"] and c["candidate_id"] and c["section"] for c in chunks)
    assert [c["chunk_index"] for c in chunks] == sorted(c["chunk_index"] for c in chunks)


def test_job_description_is_chunked_with_job_id(orch):
    job, cands = _setup(orch, 2)
    jc = orch.repo.get_chunks(doc_type="job", job_id=job)
    assert jc and all(c["job_id"] == job and c["candidate_id"] is None for c in jc)
    rows = retrieval.job_driven_evidence(orch.repo, cands[0][0], job)
    assert len(rows) == len(jc)


def test_unmatched_query_returns_nothing_instead_of_guessing(orch):
    _, cands = _setup(orch, 2)
    assert retrieval.retrieve(orch.repo, candidate_id=cands[0][0], query="astronaut cryptozoology", k=3) == []


def test_skill_alias_expansion_finds_node_when_asked_for_nodejs():
    chunks = [{"chunk_index": 0, "text": "Built services with Node.js and Express."},
              {"chunk_index": 1, "text": "Studied thermodynamics and fluid mechanics."}]
    hits = retrieval.rank_chunks(chunks, "nodejs experience", 1)
    assert hits and "Node.js" in hits[0]["text"]
