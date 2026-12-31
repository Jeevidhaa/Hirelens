"""A2A message log behaviour and the ChromaDB vector layer (tested with a deterministic embedder)."""
import hashlib
import math
from datetime import date

import pytest

from services import demo, retrieval
from tests.helpers import ingest, make_job

TODAY = date(2026, 11, 4)


class HashingEmbedding:
    """Deterministic stand-in for MiniLM so the vector plumbing can be tested offline."""
    dims = 256

    def __init__(self):
        pass

    def __call__(self, input):
        out = []
        for text in input:
            v = [0.0] * self.dims
            for tok in retrieval.tokenize(text):
                v[int(hashlib.md5(tok.encode()).hexdigest(), 16) % self.dims] += 1.0
            n = math.sqrt(sum(x * x for x in v)) or 1.0
            out.append([x / n for x in v])
        return out

    @staticmethod
    def name():
        return "hashing-test-embedding"

    def get_config(self):
        return {}

    @staticmethod
    def build_from_config(config):
        return HashingEmbedding()

    def is_legacy(self):
        return False

    def embed_query(self, input):
        return self(input)

    def embed_documents(self, input):
        return self(input)

    def default_space(self):
        return "cosine"

    def supported_spaces(self):
        return ["cosine", "l2", "ip"]


@pytest.fixture()
def vec(orch, tmp_path):
    pytest.importorskip("chromadb")
    orch.index = retrieval.VectorIndex(tmp_path / "chroma", HashingEmbedding(), "test index", "hash", max_distance=0.9)
    return orch


def test_a2a_log_records_the_chain_and_rejections(orch):
    job = make_job(orch)
    fname, data, _t, _ = demo.make_documents(1, seed=6, today=TODAY)[0]
    res = ingest(orch, fname, data, [job])
    orch.change_status(res["applications"][0], "shortlisted", "Good coverage of requirements")
    msgs = orch.repo.recent_agent_messages()
    kinds = {(m["sender"], m["receiver"], m["kind"]) for m in msgs}
    assert ("resume_screening", "job_matching", "shortlisted_profile") in kinds
    assert ("orchestrator", "interview_coordination", "shortlist_approved") in kinds
    assert all(m["status"] == "completed" for m in msgs)
    bad = orch.bus.send("resume_screening", "candidate_ranking", "make_coffee", {})
    assert bad["ok"] is False and orch.repo.recent_agent_messages(1)[0]["status"] == "rejected"


def test_low_match_candidates_are_forwarded_not_dropped(orch):
    job = make_job(orch, required_skills=["Kubernetes", "Terraform", "Ansible", "Jenkins"], min_experience=9)
    fname, data, _t, _ = demo.make_documents(1, seed=7, today=TODAY)[0]
    ingest(orch, fname, data, [job])
    kinds = [m["kind"] for m in orch.repo.recent_agent_messages()]
    assert "low_match_for_review" in kinds and len(orch.rank_job(job)) == 1


def test_vector_index_stores_chunks_with_metadata_and_filters_by_candidate(vec):
    job = make_job(vec)
    cands = []
    for fname, data, truth, _ in demo.make_documents(6, seed=51, today=TODAY):
        cands.append((ingest(vec, fname, data, [job])["candidate_id"], truth))
    assert vec.index.count() >= len(cands) * 3
    total = vec.repo.get_chunks(doc_type="resume")
    assert vec.index.count() >= len(total)
    for cid, truth in cands:
        mine = {c["id"] for c in vec.repo.get_chunks(doc_type="resume", candidate_id=cid)}
        for q, _ in truth.facts[:3]:
            ids = [i for i, _d in vec.index.query(candidate_id=cid, text=q, k=10, max_distance=2.0)]
            assert ids and set(ids) <= mine


def test_hybrid_retrieval_finds_the_planted_fact_and_reports_how(vec):
    job = make_job(vec)
    pairs = [(ingest(vec, f, d, [job])["candidate_id"], t) for f, d, t, _ in demo.make_documents(10, seed=52, today=TODAY)]
    for cid, truth in pairs:
        for question, expected in truth.facts:
            hits = retrieval.retrieve(vec.repo, candidate_id=cid, query=question, k=2, index=vec.index)
            assert any(expected in h["text"] for h in hits), question
            assert all(h["via"] in {"keyword", "vector", "keyword + vector"} for h in hits)


def test_semantic_fallback_is_marked_when_the_skill_is_not_named(vec):
    job = make_job(vec)
    fname, data, truth, _ = demo.make_documents(1, seed=53, today=TODAY)[0]
    cid = ingest(vec, fname, data, [job])["candidate_id"]
    ev = retrieval.evidence_for_requirements(vec.repo, cid, ["Underwater Basket Weaving"], index=vec.index)
    assert all(h["via"].startswith("semantic") for h in ev["Underwater Basket Weaving"])  # empty or clearly marked
    ev2 = retrieval.evidence_for_requirements(vec.repo, cid, [sorted(truth.skills)[0]], index=vec.index)
    assert ev2[sorted(truth.skills)[0]] and all(h["via"] == "keyword" for h in ev2[sorted(truth.skills)[0]])


def test_null_index_is_honest_about_being_off():
    n = retrieval.NullIndex("model missing")
    assert n.active is False and "off" in n.label and n.query() == []
