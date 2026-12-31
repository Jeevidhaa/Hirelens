"""Download the embedding model once, so vector search works offline during the demo.

Run:  python tools/warm_models.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import config  # noqa: E402

try:
    from chromadb.utils import embedding_functions

    ef = embedding_functions.SentenceTransformerEmbeddingFunction(model_name=config.EMBED_MODEL)
    vec = ef(["hello world"])
    print(f"OK: model '{config.EMBED_MODEL}' is ready ({len(vec[0])} dimensions). Vector search will be active.")
except Exception as exc:
    print(f"FAILED: {type(exc).__name__}: {exc}")
    print("The app still works with keyword search. Check your internet connection and that requirements-rag.txt is installed.")
    sys.exit(1)
