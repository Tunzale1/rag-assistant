"""Retrieval evaluation, independent of the LLM.

Run from the project root:   python -m eval.retrieval_eval

For each labeled question we rank ALL chunks and record where the expected chunk
lands. Reports hit-rate@k (was the right chunk in the top-k?) and MRR, plus a
check of the similarity threshold (MIN_SCORE) against in-scope and out-of-scope queries.

Writes eval/retrieval_results.md and eval/retrieval_results.json
"""
import json

from src import config
from src.retrieve import retrieve

OUT_MD = config.ROOT / "eval" / "retrieval_results.md"
OUT_JSON = config.ROOT / "eval" / "retrieval_results.json"

# (question, the ONE chunk that contains the answer)
LABELED = [
    ("How much can I spend on a hotel per night in Norway?", "01_employee_handbook.md#6"),
    ("How many sick days can I take without a doctor's note?", "01_employee_handbook.md#3"),
    ("Which days am I required to be in the office?", "01_employee_handbook.md#5"),
    ("What is the top speed of the NV-300 when it is loaded?", "02_nv300_product_manual.md#2"),
    ("How long is the warranty on the NV-300?", "02_nv300_product_manual.md#6"),
    ("What should I do if I lose my security key?", "03_it_security_policy.md#3"),
    ("How long are backups kept?", "03_it_security_policy.md#7"),
    ("How large was the Series B funding round?", "04_company_history_faq.md#3"),
    ("What are the customer support hours?", "04_company_history_faq.md#5.1"),
    ("How long does the NV-300 run on one battery charge?", "02_nv300_product_manual.md#2"),
]

# Not in the documents: used only to check where the similarity threshold sits
OUT_OF_SCOPE = [
    "What is the CEO's salary?",
    "Who won the 2022 FIFA World Cup?",
    "What is the NV-300's price?",
    "What is Nordvale's policy on bringing pets to the office?",
]

KS = [1, 2, 3, 4, 5]


def main():
    rows = []
    for q, expected in LABELED:
        ranked = retrieve(q, k=100)  # clamped to index size: full ranking
        ids = [r["chunk_id"] for r in ranked]
        rank = ids.index(expected) + 1
        rows.append({"question": q, "expected": expected, "rank": rank,
                     "expected_score": round(ranked[rank - 1]["score"], 3),
                     "top1": ids[0], "top1_score": round(ranked[0]["score"], 3)})

    n = len(rows)
    hit = {k: sum(r["rank"] <= k for r in rows) / n for k in KS}
    mrr = sum(1 / r["rank"] for r in rows) / n
    passes_gate = sum(r["expected_score"] >= config.MIN_SCORE for r in rows)

    oos = [{"question": q, "top1_score": round(retrieve(q, k=1)[0]["score"], 3)}
           for q in OUT_OF_SCOPE]
    for o in oos:
        o["passes_gate"] = o["top1_score"] >= config.MIN_SCORE

    OUT_JSON.write_text(json.dumps(
        {"k_default": config.TOP_K, "min_score": config.MIN_SCORE, "hit_rate": hit,
         "mrr": mrr, "labeled": rows, "out_of_scope": oos}, indent=2, ensure_ascii=False),
        encoding="utf-8")

    md = ["# Retrieval evaluation\n",
          f"Embedding model `{config.EMBED_MODEL}`, {n} labeled questions, "
          f"headline k={config.TOP_K}, min_score={config.MIN_SCORE}.\n",
          "| # | Question | Expected chunk | Rank of expected | Score | Top-1 returned |",
          "|---|---|---|---|---|---|"]
    for i, r in enumerate(rows, 1):
        flag = "" if r["rank"] == 1 else " (miss at k=1)"
        md.append(f"| {i} | {r['question']} | {r['expected']} | {r['rank']}{flag} | "
                  f"{r['expected_score']} | {r['top1']} ({r['top1_score']}) |")
    md += ["", "## Hit-rate", "", "| k | hit-rate@k |", "|---|---|"]
    md += [f"| {k} | {hit[k]:.0%} ({round(hit[k]*n)}/{n}) |" for k in KS]
    md += ["", f"**Headline: hit-rate@{config.TOP_K} = {hit[config.TOP_K]:.0%}.** "
               f"MRR = {mrr:.2f}.", "",
           "## Similarity threshold check", "",
           f"- Expected chunk scored >= {config.MIN_SCORE} (would pass the gate): "
           f"{passes_gate}/{n}",
           f"- Lowest expected-chunk score: {min(r['expected_score'] for r in rows)}", "",
           "| Out-of-scope question | Top-1 score | Passes gate? |", "|---|---|---|"]
    md += [f"| {o['question']} | {o['top1_score']} | {'yes' if o['passes_gate'] else 'no'} |"
           for o in oos]
    OUT_MD.write_text("\n".join(md) + "\n", encoding="utf-8")

    print("\n".join(md))
    print(f"\nWrote {OUT_MD}\nWrote {OUT_JSON}")


if __name__ == "__main__":
    main()