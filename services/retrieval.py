"""Evidence retrieval over resume and job-description chunks.

This is lexical retrieval (BM25 with light stemming and skill-alias expansion).
It is NOT vector search and is labelled as such everywhere in the app.
"""
from __future__ import annotations

import math
import re
from collections import Counter
from pathlib import Path

from services import parsing
from services import skills as skill_lib

STOPWORDS = set(
    "a an and are as at be by for from has have he in is it its of on or that the this to was were with "
    "which what who whom how does did do candidate candidates her his their they work worked used using use "
    "any about experience".split()
)
MAX_CHUNK_CHARS = 520


def tokenize(text: str) -> list[str]:
    toks = re.findall(r"[a-z0-9][a-z0-9+#.]*", text.lower())
    out = []
    for t in toks:
        t = t.strip(".")
        if not t or t in STOPWORDS:
            continue
        if len(t) > 3 and t.endswith("ies"):
            t = t[:-3] + "y"
        elif len(t) > 3 and t.endswith("s") and not t.endswith("ss"):
            t = t[:-1]
        out.append(t)
    return out


def chunk_pages(pages: list[str], paged: bool = True) -> list[dict]:
    """Split page texts into section-aware chunks with section, page and chunk_index metadata."""
    chunks: list[dict] = []
    section = "header"
    idx = 0
    for page_no, page in enumerate(pages, start=1):
        buf: list[str] = []

        def flush():
            nonlocal idx
            text = " ".join(s.strip() for s in buf if s.strip()).strip()
            buf.clear()
            if len(text) >= 12:
                chunks.append({"section": section, "page": page_no if paged else None,
                               "chunk_index": idx, "text": text})
                idx += 1

        for line in page.splitlines():
            sec = parsing.heading_of(line)
            if sec:
                flush()
                section = sec
                continue
            if not line.strip():
                if sum(len(b) for b in buf) > 80:
                    flush()
                continue
            buf.append(line)
            if sum(len(b) for b in buf) >= MAX_CHUNK_CHARS:
                flush()
        flush()
    return chunks


def chunk_job_description(description: str, required: list[str], preferred: list[str]) -> list[dict]:
    chunks = chunk_pages([description or ""], paged=False)
    for ch in chunks:
        ch["section"], ch["page"] = "description", None
    base = len(chunks)
    extra = []
    if required:
        extra.append(("required skills", "Required skills: " + ", ".join(required)))
    if preferred:
        extra.append(("preferred skills", "Preferred skills: " + ", ".join(preferred)))
    for i, (sec, text) in enumerate(extra):
        chunks.append({"section": sec, "page": None, "chunk_index": base + i, "text": text})
    return chunks


def expand_query(query: str) -> list[str]:
    tokens = tokenize(query)
    for canon in skill_lib.find_skills(query, skills_context=True):
        tokens += tokenize(canon)
        tokens += [t for a in skill_lib.SKILLS.get(canon, []) for t in tokenize(a)]
    return tokens


class BM25:
    def __init__(self, docs: list[list[str]], k1: float = 1.5, b: float = 0.75):
        self.docs, self.k1, self.b = docs, k1, b
        self.N = len(docs)
        self.avgdl = (sum(len(d) for d in docs) / self.N) if self.N else 0.0
        df: Counter = Counter()
        for d in docs:
            df.update(set(d))
        self.idf = {t: math.log(1 + (self.N - n + 0.5) / (n + 0.5)) for t, n in df.items()}
        self.tf = [Counter(d) for d in docs]

    def score(self, query_tokens: list[str], i: int) -> float:
        if not self.avgdl:
            return 0.0
        dl = len(self.docs[i])
        s = 0.0
        for t in set(query_tokens):
            f = self.tf[i].get(t, 0)
            if f:
                s += self.idf.get(t, 0.0) * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * dl / self.avgdl))
        return s


# Words in a question that point at a resume section. Lexical search cannot bridge the gap between
# "company" in a question and "Software Engineer at X" in the text, so these hints add a small prior.
SECTION_HINTS = {
    "experience": {"company", "employer", "organisation", "organization", "worked", "role", "job", "position", "employment", "internship"},
    "education": {"college", "university", "degree", "studied", "education", "school", "graduated", "qualification"},
    "projects": {"project", "built", "developed", "deployed", "implemented"},
    "skills": {"skill", "skills", "technologies", "tools", "proficient"},
    "achievements": {"award", "awards", "won", "win", "achievement", "achievements", "hackathon", "prize", "winner"},
}


def _hinted_sections(query: str) -> set[str]:
    words = set(re.findall(r"[a-z]+", query.lower()))
    return {sec for sec, hints in SECTION_HINTS.items() if words & hints}


def rank_chunks(chunks: list[dict], query: str, k: int = 3) -> list[dict]:
    """Rank already-filtered chunks. Returns copies with a 'score' field; zero-score chunks are dropped."""
    if not chunks:
        return []
    bm = BM25([tokenize(c["text"]) for c in chunks])
    q = expand_query(query)
    hinted = _hinted_sections(query)
    scored = []
    for i, c in enumerate(chunks):
        sc = bm.score(q, i)
        if c.get("section") in hinted:
            sc = sc * 1.5 + 0.3
        scored.append((sc, i))
    scored = [s for s in scored if s[0] > 0]
    scored.sort(key=lambda x: (-x[0], chunks[x[1]]["chunk_index"]))
    return [{**chunks[i], "score": round(sc, 3)} for sc, i in scored[:k]]


class NullIndex:
    """Used when the vector stack is not installed or the embedding model cannot load."""
    active = False

    def __init__(self, reason: str):
        self.reason = reason
        self.label = "Keyword search (BM25). Vector index is off: " + reason
        self.model = ""

    def add_resume(self, repo, resume_id, candidate_id):
        pass

    def add_job(self, repo, job_id):
        pass

    def query(self, **kw):
        return []

    def count(self) -> int:
        return 0

    def delete_candidates(self, ids):
        pass


class VectorIndex:
    """ChromaDB collection of chunk embeddings. Every query is filtered by candidate_id metadata."""
    active = True

    def __init__(self, path, embedding_function, label: str, model: str, max_distance: float = 0.8):
        import chromadb

        self.client = chromadb.PersistentClient(path=str(path))
        self.col = self.client.get_or_create_collection("chunks", embedding_function=embedding_function,
                                                        metadata={"hnsw:space": "cosine"})
        self.label, self.model, self.max_distance = label, model, max_distance

    @classmethod
    def create(cls, base_dir):
        import config

        if not config.USE_VECTOR:
            return NullIndex("disabled in settings (USE_VECTOR=0)")
        try:
            from chromadb.utils import embedding_functions

            ef = embedding_functions.SentenceTransformerEmbeddingFunction(model_name=config.EMBED_MODEL)
            ef(["warm up"])  # load the model now so a failure is caught at start, not mid-demo
            return cls(Path(base_dir) / "chroma", ef, f"Hybrid: vector search ({config.EMBED_MODEL}) fused with BM25", config.EMBED_MODEL)
        except Exception as exc:
            return NullIndex(f"{type(exc).__name__}. Install requirements-rag.txt and allow the one-time model download")

    def _upsert(self, chunks: list[dict], extra: dict):
        if not chunks:
            return
        self.col.upsert(
            ids=[c["id"] for c in chunks], documents=[c["text"] for c in chunks],
            metadatas=[{"doc_type": c["doc_type"], "candidate_id": c.get("candidate_id") or "", "resume_id": c.get("resume_id") or "",
                        "job_id": c.get("job_id") or "", "section": c["section"], "page": c["page"] if c.get("page") else -1,
                        "chunk_index": c["chunk_index"], **extra} for c in chunks])

    def add_resume(self, repo, resume_id: str, candidate_id: str):
        self._upsert(repo.get_chunks(doc_type="resume", candidate_id=candidate_id, resume_id=resume_id), {})

    def add_job(self, repo, job_id: str):
        self._upsert(repo.get_chunks(doc_type="job", job_id=job_id), {})

    def count(self) -> int:
        return self.col.count()

    def delete_candidates(self, ids):
        for cid in ids:
            self.col.delete(where={"candidate_id": cid})

    def query(self, *, candidate_id: str, text: str, k: int = 5, resume_id: str | None = None,
              max_distance: float | None = None) -> list[tuple[str, float]]:
        conds = [{"doc_type": "resume"}, {"candidate_id": candidate_id}]
        if resume_id:
            conds.append({"resume_id": resume_id})
        n = self.col.count()
        if not n:
            return []
        res = self.col.query(query_texts=[text], n_results=min(k, n), where={"$and": conds})
        limit = self.max_distance if max_distance is None else max_distance
        return [(i, d) for i, d in zip(res["ids"][0], res["distances"][0]) if d <= limit]


def retrieve(repo, *, candidate_id: str, query: str, resume_id: str | None = None, k: int = 3, index=None) -> list[dict]:
    """Hybrid retrieval. Candidate and document filters are enforced before any scoring.

    Keyword (BM25) hits and vector hits are merged with reciprocal rank fusion when a vector index is active.
    """
    chunks = repo.get_chunks(doc_type="resume", candidate_id=candidate_id, resume_id=resume_id)
    by_id = {c["id"]: c for c in chunks}
    lexical = rank_chunks(chunks, query, max(k * 2, 6))
    if index is None or not index.active:
        return [{**h, "via": "keyword"} for h in lexical[:k]]
    vector = [(i, d) for i, d in index.query(candidate_id=candidate_id, text=query, k=max(k * 2, 6), resume_id=resume_id) if i in by_id]
    fused: dict[str, dict] = {}
    for rank, h in enumerate(lexical):
        fused.setdefault(h["id"], {**h, "rrf": 0.0, "via": "keyword"})["rrf"] += 1 / (60 + rank)
    for rank, (cid, dist) in enumerate(vector):
        entry = fused.setdefault(cid, {**by_id[cid], "score": 0.0, "rrf": 0.0, "via": "vector"})
        entry["rrf"] += 1 / (60 + rank)
        entry["distance"] = round(dist, 3)
        if entry["via"] == "keyword":
            entry["via"] = "keyword + vector"
    ordered = sorted(fused.values(), key=lambda e: (-e["rrf"], e["chunk_index"]))
    out = ordered[:k]
    if lexical and lexical[0]["id"] not in {e["id"] for e in out}:
        out = [fused[lexical[0]["id"]]] + out[: k - 1]  # the best keyword hit is never pushed out by vector noise
    for e in out:
        e["score"] = round(e["rrf"] * 100, 2)
    return out


def evidence_for_requirements(repo, candidate_id: str, requirements: list[str], k: int = 2, index=None) -> dict[str, list[dict]]:
    """For each requirement, the best supporting resume snippets.

    Snippets that literally mention the requirement come first. If none do and a vector index is active,
    semantically close snippets are offered and marked as such.
    """
    chunks = repo.get_chunks(doc_type="resume", candidate_id=candidate_id)
    by_id = {c["id"]: c for c in chunks}
    out: dict[str, list[dict]] = {}
    for req in requirements:
        pat = skill_lib.mention_pattern(req)
        mentioning = [c for c in chunks if pat.search(c["text"])]
        hits = rank_chunks(mentioning, req, k) or [{**c, "score": 0.0} for c in mentioning[:k]]
        hits = [{**h, "via": "keyword"} for h in hits]
        if not hits and index is not None and index.active:
            near = [(i, d) for i, d in index.query(candidate_id=candidate_id, text=req, k=k, max_distance=0.55) if i in by_id]
            hits = [{**by_id[i], "score": round(1 - d, 3), "via": "semantic (wording differs)", "distance": round(d, 3)} for i, d in near]
        out[req] = hits
    return out


def job_driven_evidence(repo, candidate_id: str, job_id: str, k: int = 2, index=None) -> list[dict]:
    """Use each job-description chunk as a query against the candidate's resume chunks."""
    job_chunks = repo.get_chunks(doc_type="job", job_id=job_id)
    return [{"requirement": jc["text"], "section": jc["section"],
             "hits": retrieve(repo, candidate_id=candidate_id, query=jc["text"], k=k, index=index)} for jc in job_chunks]
