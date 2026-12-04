"""Top-k similarity search over the persisted FAISS index."""
import argparse

from . import config
from .index import ensure_index, embed_texts

_index = None
_chunks = None


def _load():
    """Load the persisted index once per process (built only if missing/stale)."""
    global _index, _chunks
    if _index is None:
        _index, _chunks = ensure_index()
    return _index, _chunks


def retrieve(query: str, k: int = config.TOP_K):
    """Return the k most similar chunks to `query`, best first.

    Each result is a dict: rank, score (cosine similarity), chunk_id, source,
    section, text.
    """
    index, chunks = _load()
    k = max(1, min(k, index.ntotal))
    scores, ids = index.search(embed_texts([query]), k)
    return [
        {"rank": r, "score": float(s), **chunks[i]}
        for r, (s, i) in enumerate(zip(scores[0], ids[0]), start=1)
    ]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Show top-k chunks for a query")
    parser.add_argument("query", nargs="*", help="question(s); runs a demo set if omitted")
    parser.add_argument("-k", type=int, default=config.TOP_K)
    args = parser.parse_args()

    demo = [
        "How many days of annual leave do I get?",
        "How long does the NV-300 battery last?",
        "How often do I have to change my password?",
        "What is the CEO's salary?",              # NOT in the documents
        "How do I bake sourdough bread?",         # NOT in the documents
    ]
    queries = [" ".join(args.query)] if args.query else demo
    for q in queries:
        print(f"\nQuery: {q}  (k={args.k})")
        for r in retrieve(q, args.k):
            print(f"  #{r['rank']} {r['score']:.3f}  [{r['chunk_id']}] {r['section']}")