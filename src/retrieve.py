"""Top-k similarity search over the persisted FAISS index, with optional re-ranking."""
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


def retrieve(query: str, k: int = config.TOP_K, rerank=None):
    """Return the k best chunks for `query`, best first.

    rerank=None uses config.USE_RERANK. With re-ranking, the dense top
    RERANK_CANDIDATES are re-ordered by a cross-encoder (chunks beyond that pool keep
    their dense order after them). 'score' is ALWAYS the dense cosine similarity, so
    the MIN_SCORE relevance gate means the same thing with or without re-ranking.

    Each result: rank, score, chunk_id, source, section, text (+ rerank_score).
    """
    use_rerank = config.USE_RERANK if rerank is None else rerank
    index, chunks = _load()
    k = max(1, min(k, index.ntotal))
    fetch = min(max(k, config.RERANK_CANDIDATES), index.ntotal) if use_rerank else k
    scores, ids = index.search(embed_texts([query]), fetch)
    results = [{"score": float(s), **chunks[i]} for s, i in zip(scores[0], ids[0])]

    if use_rerank:
        from .rerank import rerank as cross_rerank  # lazy: model only loaded when used
        pool = config.RERANK_CANDIDATES
        results = cross_rerank(query, results[:pool]) + results[pool:]

    results = results[:k]
    for r, item in enumerate(results, start=1):
        item["rank"] = r
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Show top-k chunks for a query")
    parser.add_argument("query", nargs="*", help="question(s); runs a demo set if omitted")
    parser.add_argument("-k", type=int, default=config.TOP_K)
    parser.add_argument("--rerank", action="store_true", help="re-rank dense candidates")
    args = parser.parse_args()

    demo = [
        "How many days of annual leave do I get?",
        "How long does the NV-300 run on one battery charge?",
        "What are the customer support hours?",
        "What is the CEO's salary?",              # NOT in the documents
    ]
    queries = [" ".join(args.query)] if args.query else demo
    for q in queries:
        print(f"\nQuery: {q}  (k={args.k}, rerank={args.rerank or config.USE_RERANK})")
        for r in retrieve(q, args.k, rerank=True if args.rerank else None):
            extra = f"  rerank {r['rerank_score']:.2f}" if "rerank_score" in r else ""
            print(f"  #{r['rank']} {r['score']:.3f}{extra}  [{r['chunk_id']}] {r['section']}")