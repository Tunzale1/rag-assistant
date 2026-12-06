"""Retrieval evaluation, independent of the LLM.

Run from the project root:   python -m eval.retrieval_eval

Compares two pipelines on the same labeled questions:
  dense          FAISS cosine similarity only
  dense+rerank   dense top-N re-ordered by a cross-encoder

For each question we rank ALL chunks and record where the expected chunk lands,
then report hit-rate@k and MRR. Also checks the MIN_SCORE similarity gate.

Writes eval/retrieval_results.md and eval/retrieval_results.json
"""
import json

from src import config
from src.retrieve import retrieve

OUT_MD = config.ROOT / "eval" / "retrieval_results.md"
OUT_JSON = config.ROOT / "eval" / "retrieval_results.json"

# (question, the ONE chunk that contains the answer, group)
LABELED = [
    ("How much can I spend on a hotel per night in Norway?", "01_employee_handbook.md#6", "core"),
    ("How many sick days can I take without a doctor's note?", "01_employee_handbook.md#3", "core"),
    ("Which days am I required to be in the office?", "01_employee_handbook.md#5", "core"),
    ("What is the top speed of the NV-300 when it is loaded?", "02_nv300_product_manual.md#2", "core"),
    ("How long is the warranty on the NV-300?", "02_nv300_product_manual.md#6", "core"),
    ("What should I do if I lose my security key?", "03_it_security_policy.md#3", "core"),
    ("How long are backups kept?", "03_it_security_policy.md#7", "core"),
    ("How large was the Series B funding round?", "04_company_history_faq.md#3", "core"),
    ("What are the customer support hours?", "04_company_history_faq.md#5.1", "core"),
    ("How long does the NV-300 run on one battery charge?", "02_nv300_product_manual.md#2", "core"),
    # added for the multi-format bonus: answers live in a PDF and in an HTML page
    ("How long does the initial grid calibration take?", "05_nv300_quickstart.pdf#1", "formats"),
    ("Which port does the fleet controller use?", "05_nv300_quickstart.pdf#2", "formats"),
    ("How much is the relocation package for new hires?", "06_careers_page.html#3", "formats"),
    ("How many weeks does the summer internship last?", "06_careers_page.html#4", "formats"),
]

# Not in the documents: used only to check where the similarity gate sits
OUT_OF_SCOPE = [
    "What is the CEO's salary?",
    "Who won the 2022 FIFA World Cup?",
    "What is the NV-300's price?",
    "What is Nordvale's policy on bringing pets to the office?",
]

KS = [1, 2, 3, 4, 5]


def rank_of(question, expected, rerank):
    ids = [r["chunk_id"] for r in retrieve(question, k=100, rerank=rerank)]
    return ids.index(expected) + 1


def metrics(rows, key):
    n = len(rows)
    out = {f"hit@{k}": sum(r[key] <= k for r in rows) / n for k in KS}
    out["mrr"] = sum(1 / r[key] for r in rows) / n
    return out


def main():
    rows = []
    for q, expected, group in LABELED:
        dense = retrieve(q, k=100, rerank=False)
        ids = [r["chunk_id"] for r in dense]
        pos = ids.index(expected)
        rows.append({"question": q, "expected": expected, "group": group,
                     "rank_dense": pos + 1, "expected_score": round(dense[pos]["score"], 3),
                     "top1_dense": ids[0], "top1_score": round(dense[0]["score"], 3),
                     "rank_rerank": rank_of(q, expected, True)})
        print(f"done: {q}")

    subsets = {"core (10)": [r for r in rows if r["group"] == "core"],
               "formats (4)": [r for r in rows if r["group"] == "formats"],
               "all (14)": rows}
    table = {(mode, name): metrics(sub, key)
             for name, sub in subsets.items()
             for mode, key in (("dense", "rank_dense"), ("dense+rerank", "rank_rerank"))}

    gate_pass = sum(r["expected_score"] >= config.MIN_SCORE for r in rows)
    oos = [{"question": q, "top1_score": round(retrieve(q, k=1, rerank=False)[0]["score"], 3)}
           for q in OUT_OF_SCOPE]
    for o in oos:
        o["passes_gate"] = o["top1_score"] >= config.MIN_SCORE

    OUT_JSON.write_text(json.dumps(
        {"k_default": config.TOP_K, "min_score": config.MIN_SCORE,
         "rerank_model": config.RERANK_MODEL, "rerank_candidates": config.RERANK_CANDIDATES,
         "metrics": {f"{m} | {s}": v for (m, s), v in table.items()},
         "labeled": rows, "out_of_scope": oos}, indent=2, ensure_ascii=False), encoding="utf-8")

    md = ["# Retrieval evaluation\n",
          f"Embeddings `{config.EMBED_MODEL}`; re-ranker `{config.RERANK_MODEL}` over the dense "
          f"top-{config.RERANK_CANDIDATES}. {len(rows)} labeled questions (10 core + 4 added for "
          f"PDF/HTML). Headline k={config.TOP_K}, min_score={config.MIN_SCORE}.\n",
          "## Per question: rank of the expected chunk (1 = best)\n",
          "| # | Question | Expected chunk | Dense rank | Rerank rank | Dense top-1 |",
          "|---|---|---|---|---|---|"]
    for i, r in enumerate(rows, 1):
        md.append(f"| {i} | {r['question']} | {r['expected']} | {r['rank_dense']} | "
                  f"{r['rank_rerank']} | {r['top1_dense']} ({r['top1_score']}) |")
    md += ["", "## Hit-rate@k and MRR\n",
           "| Pipeline | Questions | " + " | ".join(f"hit@{k}" for k in KS) + " | MRR |",
           "|---|---|" + "---|" * (len(KS) + 1)]
    for (mode, name), m in table.items():
        md.append(f"| {mode} | {name} | " + " | ".join(f"{m[f'hit@{k}']:.0%}" for k in KS)
                  + f" | {m['mrr']:.2f} |")
    core_d, core_r = table[("dense", "core (10)")], table[("dense+rerank", "core (10)")]
    md += ["", f"**Headline (core 10, k={config.TOP_K}): dense hit-rate "
               f"{core_d[f'hit@{config.TOP_K}']:.0%} vs dense+rerank "
               f"{core_r[f'hit@{config.TOP_K}']:.0%}.**", "",
           "## Similarity gate check (dense cosine scores)\n",
           f"- Expected chunk scored >= {config.MIN_SCORE} (passes the gate): {gate_pass}/{len(rows)}",
           f"- Lowest expected-chunk score: {min(r['expected_score'] for r in rows)}", "",
           "| Out-of-scope question | Top-1 score | Passes gate? |", "|---|---|---|"]
    md += [f"| {o['question']} | {o['top1_score']} | {'yes' if o['passes_gate'] else 'no'} |"
           for o in oos]
    OUT_MD.write_text("\n".join(md) + "\n", encoding="utf-8")

    print("\n" + "\n".join(md))
    print(f"\nWrote {OUT_MD}\nWrote {OUT_JSON}")


if __name__ == "__main__":
    main()