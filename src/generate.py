"""Grounded (RAG) vs. ungrounded (parametric-only) answer generation with Ollama."""
import argparse

import ollama

from . import config
from .retrieve import retrieve

REFUSAL = "I don't know based on the provided documents."

# ---- Grounded prompt: CONTEXT (retrieved chunks) is kept separate from QUESTION ----
GROUNDED_SYSTEM = (
    "You are a question-answering assistant for the Nordvale Robotics document set.\n"
    "Answer ONLY using the text inside the CONTEXT block. Do not use any outside knowledge.\n"
    "If the CONTEXT does not contain the answer, reply exactly: "
    f'"{REFUSAL}"\n'
    "Be concise. Some context passages may be irrelevant; ignore them."
)

GROUNDED_USER = """CONTEXT:
{context}

QUESTION:
{question}"""

# ---- Ungrounded baseline: the question alone, no documents ----
UNGROUNDED_SYSTEM = "You are a helpful assistant. Answer the question concisely."


def build_context(chunks):
    """Number each retrieved chunk and label it with its id, so the source is explicit."""
    return "\n\n".join(f"[{i}] (source: {c['chunk_id']})\n{c['text']}"
                       for i, c in enumerate(chunks, start=1))


def _chat(system, user):
    resp = ollama.chat(
        model=config.LLM_MODEL,
        messages=[{"role": "system", "content": system},
                  {"role": "user", "content": user}],
        options={"temperature": 0},  # deterministic, so with/without comparisons are repeatable
    )
    return resp["message"]["content"].strip()


def answer(question, use_retrieval=True, k=config.TOP_K, min_score=config.MIN_SCORE, rerank=None):
    """Answer a question. With use_retrieval=False the vector store is never touched.

    Returns a dict:
      answer     the text
      mode       "rag" or "no_retrieval"
      retrieved  chunks injected into the prompt (id, section, score)
      sources    chunks to cite: same as retrieved, but empty if the model refused
      refused    True if the answer is the "I don't know" refusal
      gated      True if we refused WITHOUT calling the LLM (no chunk passed min_score)
    """
    if not use_retrieval:
        return {"answer": _chat(UNGROUNDED_SYSTEM, question), "mode": "no_retrieval",
                "retrieved": [], "sources": [], "refused": False, "gated": False}

    extra = {} if rerank is None else {"rerank": rerank}
    chunks = [c for c in retrieve(question, k, **extra) if c["score"] >= min_score]
    if not chunks:  # nothing relevant: refuse without asking the LLM
        return {"answer": REFUSAL, "mode": "rag", "retrieved": [], "sources": [],
                "refused": True, "gated": True}

    user_prompt = GROUNDED_USER.format(context=build_context(chunks), question=question)
    text = _chat(GROUNDED_SYSTEM, user_prompt)
    retrieved = [{"chunk_id": c["chunk_id"], "section": c["section"],
                  "score": round(c["score"], 3)} for c in chunks]
    refused = REFUSAL.rstrip(".").lower() in text.lower()
    return {"answer": text, "mode": "rag", "retrieved": retrieved,
            "sources": [] if refused else retrieved, "refused": refused, "gated": False}


def format_result(result):
    lines = [f"[{result['mode']}] {result['answer']}"]
    if result["mode"] == "rag":
        if result["sources"]:
            lines.append("Sources (retrieved context):")
            lines += [f"  - {s['chunk_id']} ({s['section']}, score {s['score']})"
                      for s in result["sources"]]
        elif result["gated"]:
            lines.append("Sources: none (no chunk passed the relevance threshold)")
        else:
            lines.append("Sources: none (retrieved chunks did not contain the answer)")
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Ask a question about the documents")
    parser.add_argument("question", nargs="+")
    parser.add_argument("-k", type=int, default=config.TOP_K)
    parser.add_argument("--no-retrieval", action="store_true", help="LLM alone, no documents")
    args = parser.parse_args()
    q = " ".join(args.question)
    print(format_result(answer(q, use_retrieval=not args.no_retrieval, k=args.k)))