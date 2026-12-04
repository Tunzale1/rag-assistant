"""Embed chunks and persist a FAISS index to disk.

- build_index():  chunk -> embed -> write index/faiss.index, chunks.json, meta.json
- load_index():   read them back (no re-embedding)
- ensure_index(): load if a valid index exists, otherwise build it once

meta.json records the embedding model and chunking settings; if they differ
from config.py the index is considered stale and is rebuilt automatically.
"""
import json
import sys

import faiss
import numpy as np
from sentence_transformers import SentenceTransformer

from . import config
from .chunking import chunk_corpus

INDEX_FILE = config.INDEX_DIR / "faiss.index"
CHUNKS_FILE = config.INDEX_DIR / "chunks.json"
META_FILE = config.INDEX_DIR / "meta.json"

_model = None


def get_embedder():
    """Load the embedding model once per process."""
    global _model
    if _model is None:
        _model = SentenceTransformer(config.EMBED_MODEL)
    return _model


def embed_texts(texts):
    """Return L2-normalised float32 vectors, so inner product == cosine similarity."""
    vecs = get_embedder().encode(
        texts, normalize_embeddings=True, show_progress_bar=False, convert_to_numpy=True
    )
    return np.asarray(vecs, dtype="float32")


def _current_meta():
    return {
        "embed_model": config.EMBED_MODEL,
        "chunk_size": config.CHUNK_SIZE,
        "chunk_overlap": config.CHUNK_OVERLAP,
    }


def build_index():
    chunks = chunk_corpus()
    vectors = embed_texts([c.text for c in chunks])

    index = faiss.IndexFlatIP(vectors.shape[1])  # exact search; fine for a small corpus
    index.add(vectors)

    config.INDEX_DIR.mkdir(parents=True, exist_ok=True)
    INDEX_FILE.write_bytes(faiss.serialize_index(index).tobytes())
    CHUNKS_FILE.write_text(
        json.dumps([c.to_dict() for c in chunks], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    META_FILE.write_text(json.dumps(_current_meta(), indent=2), encoding="utf-8")
    print(f"Built index: {index.ntotal} vectors, dim {vectors.shape[1]} -> {config.INDEX_DIR}")
    return index, [c.to_dict() for c in chunks]


def load_index():
    index = faiss.deserialize_index(np.frombuffer(INDEX_FILE.read_bytes(), dtype="uint8"))
    chunks = json.loads(CHUNKS_FILE.read_text(encoding="utf-8"))
    return index, chunks


def _index_is_valid():
    if not (INDEX_FILE.exists() and CHUNKS_FILE.exists() and META_FILE.exists()):
        return False
    return json.loads(META_FILE.read_text(encoding="utf-8")) == _current_meta()


def ensure_index(rebuild=False):
    """Load the persisted index, building it only if missing, stale, or rebuild=True."""
    if rebuild or not _index_is_valid():
        print("Building index...")
        return build_index()
    return load_index()


if __name__ == "__main__":
    index, chunks = ensure_index(rebuild="--rebuild" in sys.argv)
    print(f"Ready: {index.ntotal} vectors, {len(chunks)} chunks")

    # Quick sanity check (the real retrieval function comes next step)
    query = "How many days of annual leave do I get?"
    scores, ids = index.search(embed_texts([query]), 3)
    print(f"\nQuery: {query}")
    for score, i in zip(scores[0], ids[0]):
        print(f"  {score:.3f}  [{chunks[i]['chunk_id']}] {chunks[i]['section']}")