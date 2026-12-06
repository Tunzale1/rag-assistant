import difflib
import json
from datetime import datetime

from src import config
from src.generate import answer

OUT_MD = config.ROOT / "eval" / "grounding_results.md"
OUT_JSON = config.ROOT / "eval" / "grounding_results.json"

# (question, strings that prove the ground-truth fact is present; any match counts)
IN_SCOPE = [
    ("How many days of annual leave do full-time employees get?", ["27"]),
    ("How long does the NV-300 battery last on a full charge?", ["7.5"]),
    ("How often must passwords be rotated?", ["83"]),
    ("What does error code E58 mean?", ["temperature", "too high", "overheat"]),
    ("Who is the CISO?", ["solberg"]),
    ("Who founded Nordvale Robotics?", ["lindqvist", "reinholt"]),
    ("How many weeks of paid parental leave do primary caregivers get?", ["22"]),
    # answers that live in a PDF and in an HTML page (multi-format bonus)
    ("How long does the initial grid calibration of the NV-300 take?", ["40 minutes", "40-minute", "40 min"]),
    ("How much is the relocation package for new hires?", ["40,000", "40 000"]),
]

OUT_OF_SCOPE = [
    "What is the CEO's salary?",
    "Who won the 2022 FIFA World Cup?",
    "What is the NV-300's price?",
    "What is Nordvale's policy on bringing pets to the office?",
]


def has_fact(text, facts):
    t = text.lower()
    return any(f.lower() in t for f in facts)


def cell(text, limit=300):
    text = " ".join(text.split()).replace("|", "/")
    return text if len(text) <= limit else text[:limit].rstrip() + "..."


def main():
    rows, oos_rows = [], []

    for q, facts in IN_SCOPE:
        with_r = answer(q, use_retrieval=True)
        without_r = answer(q, use_retrieval=False)
        sim = difflib.SequenceMatcher(None, with_r["answer"].lower(),
                                      without_r["answer"].lower()).ratio()
        rows.append({
            "question": q, "expected": facts,
            "with_retrieval": with_r["answer"],
            "sources": [s["chunk_id"] for s in with_r["sources"]],
            "without_retrieval": without_r["answer"],
            "fact_with": has_fact(with_r["answer"], facts),
            "fact_without": has_fact(without_r["answer"], facts),
            "text_similarity": round(sim, 2),
            "answers_differ": sim < 0.9,
        })
        print(f"done: {q}")

    for q in OUT_OF_SCOPE:
        with_r = answer(q, use_retrieval=True)
        without_r = answer(q, use_retrieval=False)
        oos_rows.append({
            "question": q,
            "with_retrieval": with_r["answer"],
            "declined_with_retrieval": with_r["refused"],
            "stopped_by": "similarity gate" if with_r["gated"]
                          else ("LLM refusal" if with_r["refused"] else "NOT DECLINED"),
            "without_retrieval": without_r["answer"],
        })
        print(f"done (out-of-scope): {q}")

    n = len(rows)
    n_with = sum(r["fact_with"] for r in rows)
    n_without = sum(r["fact_without"] for r in rows)
    n_differ = sum(r["answers_differ"] for r in rows)
    n_flipped = sum(r["fact_with"] and not r["fact_without"] for r in rows)
    n_declined = sum(r["declined_with_retrieval"] for r in oos_rows)

    meta = {"generated": datetime.now().isoformat(timespec="seconds"),
            "llm": config.LLM_MODEL, "embedding_model": config.EMBED_MODEL,
            "top_k": config.TOP_K, "min_score": config.MIN_SCORE, "temperature": 0,
            "rerank": config.USE_RERANK}
    OUT_JSON.write_text(json.dumps({"meta": meta, "in_scope": rows, "out_of_scope": oos_rows},
                                   ensure_ascii=False, indent=2), encoding="utf-8")

    md = [f"# Grounding proof\n",
          f"LLM `{config.LLM_MODEL}` (temperature 0), embeddings `{config.EMBED_MODEL}`, "
          f"k={config.TOP_K}, min_score={config.MIN_SCORE}, rerank={config.USE_RERANK}. "
          f"Generated {meta['generated']}.\n",
          "## In-scope questions: WITH vs WITHOUT retrieval\n",
          "| # | Question | WITH retrieval | Sources | WITHOUT retrieval (LLM alone) | Fact in WITH? | Fact in WITHOUT? |",
          "|---|---|---|---|---|---|---|"]
    for i, r in enumerate(rows, 1):
        md.append(f"| {i} | {cell(r['question'])} | {cell(r['with_retrieval'])} | "
                  f"{', '.join(r['sources']) or 'none'} | {cell(r['without_retrieval'])} | "
                  f"{'yes' if r['fact_with'] else 'NO'} | {'yes' if r['fact_without'] else 'NO'} |")
    md += ["",
           f"**Ground-truth fact present with retrieval: {n_with}/{n}. Without retrieval: {n_without}/{n}.**  ",
           f"Answers that changed when retrieval was disabled (text similarity < 0.9): {n_differ}/{n}.  ",
           f"Questions answered correctly ONLY because of retrieval: {n_flipped}/{n}.\n",
           "## Out-of-scope questions (not in the documents)\n",
           "| # | Question | WITH retrieval | Declined? | Stopped by | WITHOUT retrieval (LLM alone) |",
           "|---|---|---|---|---|---|"]
    for i, r in enumerate(oos_rows, 1):
        md.append(f"| {i} | {cell(r['question'])} | {cell(r['with_retrieval'])} | "
                  f"{'yes' if r['declined_with_retrieval'] else 'NO'} | {r['stopped_by']} | "
                  f"{cell(r['without_retrieval'])} |")
    md.append(f"\n**Correctly declined with retrieval: {n_declined}/{len(oos_rows)}.**\n")
    OUT_MD.write_text("\n".join(md), encoding="utf-8")

    print("\n=== SUMMARY ===")
    print(f"Fact present WITH retrieval:    {n_with}/{n}")
    print(f"Fact present WITHOUT retrieval: {n_without}/{n}")
    print(f"Answers changed when retrieval disabled: {n_differ}/{n}")
    print(f"Correct only because of retrieval: {n_flipped}/{n}")
    print(f"Out-of-scope declined: {n_declined}/{len(oos_rows)}")
    print(f"\nWrote {OUT_MD}\nWrote {OUT_JSON}")


if __name__ == "__main__":
    main()