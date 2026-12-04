"""Anti-cheat: prove retrieval actually gates the answer.

Run from the project root:   python -m eval.anticheat

Test A  Call counting: the vector store is queried exactly once per question with
        retrieval ON and never with it OFF, and the answers measurably differ.
Test B  Counterfactual context: we edit a fact inside the retrieved chunk
        (e.g. 27 -> 41 days). If the answer follows the edited text, it is built from
        the retrieved context, not from the model's memory. (The model cannot know
        either number: the documents are fictional.)
Test C  Empty store: retrieval returns nothing -> the assistant must decline.

Writes eval/anticheat_results.md and eval/anticheat_results.json
"""
import difflib
import json

import src.generate as gen
from src import config
from eval.grounding_proof import IN_SCOPE, has_fact

OUT_MD = config.ROOT / "eval" / "anticheat_results.md"
OUT_JSON = config.ROOT / "eval" / "anticheat_results.json"
MIN_FLIPPED = 5  # task asks for >= 5 questions with genuinely different answers

ORIGINAL_RETRIEVE = gen.retrieve

# (question, text in the chunk to replace, replacement, string that must appear, string that must NOT)
COUNTERFACTUAL = [
    ("How many days of annual leave do full-time employees get?", "27 days", "41 days", "41", "27"),
    ("How often must passwords be rotated?", "every 83 days", "every 45 days", "45", "83"),
    ("How many weeks of paid parental leave do primary caregivers get?", "22 weeks", "30 weeks", "30", "22"),
    ("Who is the CISO?", "Henrik Solberg", "Karl Ottesen", "ottesen", "solberg"),
]
EMPTY_STORE_QUESTIONS = [IN_SCOPE[0][0], IN_SCOPE[2][0], IN_SCOPE[4][0]]


def cell(text, limit=200):
    text = " ".join(text.split()).replace("|", "/")
    return text if len(text) <= limit else text[:limit].rstrip() + "..."


def main():
    # ---------- Test A: call counting ----------
    calls = []

    def counting_retrieve(q, k=config.TOP_K):
        calls.append(q)
        return ORIGINAL_RETRIEVE(q, k)

    gen.retrieve = counting_retrieve
    a_rows = []
    for q, facts in IN_SCOPE:
        before = len(calls)
        on = gen.answer(q, use_retrieval=True)
        calls_on = len(calls) - before
        before = len(calls)
        off = gen.answer(q, use_retrieval=False)
        calls_off = len(calls) - before
        sim = difflib.SequenceMatcher(None, on["answer"].lower(), off["answer"].lower()).ratio()
        a_rows.append({"question": q, "store_calls_on": calls_on, "store_calls_off": calls_off,
                       "fact_on": has_fact(on["answer"], facts),
                       "fact_off": has_fact(off["answer"], facts),
                       "differ": sim < 0.9})
        print(f"A done: {q}")
    counts_ok = all(r["store_calls_on"] == 1 and r["store_calls_off"] == 0 for r in a_rows)
    flipped = sum(r["fact_on"] and not r["fact_off"] for r in a_rows)
    all_differ = all(r["differ"] for r in a_rows)
    a_pass = counts_ok and all_differ and flipped >= MIN_FLIPPED

    # ---------- Test B: counterfactual context ----------
    b_rows = []
    for q, old, new, must, must_not in COUNTERFACTUAL:
        def edited_retrieve(query, k=config.TOP_K, _o=old, _n=new):
            return [{**c, "text": c["text"].replace(_o, _n)} for c in ORIGINAL_RETRIEVE(query, k)]
        gen.retrieve = edited_retrieve
        res = gen.answer(q, use_retrieval=True)
        ans = res["answer"].lower()
        follows = must.lower() in ans and must_not.lower() not in ans
        b_rows.append({"question": q, "edit": f"{old} -> {new}", "answer": res["answer"],
                       "follows_edited_context": follows})
        print(f"B done: {q}")
    b_pass = all(r["follows_edited_context"] for r in b_rows)

    # ---------- Test C: empty store ----------
    gen.retrieve = lambda q, k=config.TOP_K: []
    c_rows = []
    for q in EMPTY_STORE_QUESTIONS:
        res = gen.answer(q, use_retrieval=True)
        c_rows.append({"question": q, "answer": res["answer"], "declined": res["refused"]})
        print(f"C done: {q}")
    c_pass = all(r["declined"] for r in c_rows)
    gen.retrieve = ORIGINAL_RETRIEVE

    verdict = {"A_call_counts_and_answers_change": a_pass,
               "B_answer_follows_edited_context": b_pass,
               "C_empty_store_declines": c_pass}
    OUT_JSON.write_text(json.dumps({"verdict": verdict, "A": a_rows, "B": b_rows, "C": c_rows},
                                   indent=2, ensure_ascii=False), encoding="utf-8")

    P = lambda ok: "PASS" if ok else "FAIL"
    md = ["# Anti-cheat: retrieval must gate the answer\n",
          f"LLM `{config.LLM_MODEL}`, k={config.TOP_K}, min_score={config.MIN_SCORE}.\n",
          f"## Test A: call counting and answer change: {P(a_pass)}\n",
          "| Question | Store calls ON | Store calls OFF | Fact ON | Fact OFF | Answer differs |",
          "|---|---|---|---|---|---|"]
    md += [f"| {cell(r['question'])} | {r['store_calls_on']} | {r['store_calls_off']} | "
           f"{'yes' if r['fact_on'] else 'NO'} | {'yes' if r['fact_off'] else 'NO'} | "
           f"{'yes' if r['differ'] else 'NO'} |" for r in a_rows]
    md += [f"\nStore called exactly once per question when ON and never when OFF: {counts_ok}. "
           f"Fact present only because of retrieval: {flipped}/{len(a_rows)} (pass needs >= {MIN_FLIPPED}).\n",
           f"## Test B: counterfactual context: {P(b_pass)}\n",
           "A fact inside the retrieved chunk is edited. The answer must follow the edit.\n",
           "| Question | Edit | Answer | Follows edit? |", "|---|---|---|---|"]
    md += [f"| {cell(r['question'])} | {r['edit']} | {cell(r['answer'])} | "
           f"{'yes' if r['follows_edited_context'] else 'NO'} |" for r in b_rows]
    md += [f"\n## Test C: empty vector store: {P(c_pass)}\n",
           "| Question | Answer | Declined? |", "|---|---|---|"]
    md += [f"| {cell(r['question'])} | {cell(r['answer'])} | {'yes' if r['declined'] else 'NO'} |"
           for r in c_rows]
    OUT_MD.write_text("\n".join(md) + "\n", encoding="utf-8")

    print("\n=== VERDICT ===")
    for name, ok in verdict.items():
        print(f"{P(ok)}  {name}")
    print(f"\nWrote {OUT_MD}\nWrote {OUT_JSON}")


if __name__ == "__main__":
    main()