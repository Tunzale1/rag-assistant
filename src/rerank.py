"""Cross-encoder re-ranking (bonus).

The dense retriever (bi-encoder) embeds query and chunk SEPARATELY, which is fast
but coarse. A cross-encoder reads the query and the chunk TOGETHER and scores how
well the chunk answers the query, which is slower but more precise, so we only use
it on the dense top-N candidates.
"""
from sentence_transformers import CrossEncoder

from . import config

_model = None


def get_reranker():
    global _model
    if _model is None:
        _model = CrossEncoder(config.RERANK_MODEL)
    return _model


def rerank(query, candidates):
    """Return candidates sorted by cross-encoder score (best first), adding 'rerank_score'."""
    if not candidates:
        return []
    scores = get_reranker().predict([(query, c["text"]) for c in candidates])
    ranked = sorted(zip(candidates, scores), key=lambda pair: -float(pair[1]))
    return [{**c, "rerank_score": float(s)} for c, s in ranked]