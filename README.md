# Document Q&A Assistant with RAG

A Retrieval-Augmented Generation system, built **from scratch** (no LangChain), that answers questions about a
document set by retrieving relevant chunks and grounding a local LLM's answer in them. The central
deliverable is the **grounding proof**: measured evidence that the assistant answers from the retrieved
documents and not from the model's own training knowledge.

- **Documents:** a fictional company, *Nordvale Robotics* (6 files: 4 Markdown, 1 PDF, 1 HTML page). Every fact
  is invented, so the model cannot know the answers from training and any correct answer must come from retrieval.
- **Embeddings:** `sentence-transformers/all-MiniLM-L6-v2` (local, free)
- **Vector store:** FAISS, persisted to disk
- **LLM:** `llama3.2:3b` through Ollama (local, free), temperature 0
- **Re-ranker (bonus):** `cross-encoder/ms-marco-MiniLM-L-6-v2`
- **UI (bonus):** Gradio chat with conversation memory

![Follow-up question answered with memory and sources](docs/ui_followup_memory.png)

## Contents

1. [Quick start](#quick-start)
2. [How it works](#how-it-works)
3. [Design decisions and justification](#design-decisions-and-justification)
4. [Results](#results)
5. [Bonus features](#bonus-features)
6. [Known limitations and failures](#known-limitations-and-failures)
7. [Requirement checklist](#requirement-checklist)
8. [Project structure](#project-structure)

---

## Quick start

```bash
# 1. Python environment
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 2. Local LLM (https://ollama.com)
ollama pull llama3.2:3b

# 3. Build the index (once; it is saved to ./index and reloaded on later runs)
python -m src.index --rebuild

# 4. Ask a question from the command line
python -m src.generate "How many days of annual leave do full-time employees get?"
python -m src.generate --no-retrieval "How many days of annual leave do full-time employees get?"

# 5. Chat UI
python app.py                         # open http://127.0.0.1:7860

# 6. Reproduce every result in this README
python -m eval.retrieval_eval         # retrieval quality, LLM not involved
python -m eval.grounding_proof        # WITH vs WITHOUT retrieval table
python -m eval.anticheat              # proves retrieval gates the answer
```

The first run downloads the embedding model (about 90 MB) and, for re-ranking, the cross-encoder (about 90 MB).
Evaluation outputs are written to `eval/*.md` and `eval/*.json` (the JSON files hold the raw, untruncated answers).

---

## How it works

```
 data/docs/*.md|pdf|html|txt|URL
            |
   loaders.py  -> (title, [section, ...])           one shape for every format
            |
   chunking.py -> chunks  "Title > Section\n text"  structure-aware, 500 chars / 100 overlap
            |
   index.py    -> MiniLM embeddings (normalised) -> FAISS IndexFlatIP -> index/ (persisted)
            |
 question -> [chat.py: rewrite follow-ups using the last turns]
            |
   retrieve.py -> dense top-10 -> cross-encoder re-rank -> top-k (k configurable)
            |
   generate.py -> drop chunks below MIN_SCORE -> if none: refuse without calling the LLM
            |                                      else build the grounded prompt
            v
        Ollama LLM -> answer + the chunk ids it was given as context
```

**The grounded prompt** (`src/generate.py`) keeps retrieved context and the question in separate, labelled blocks,
and injects only the retrieved chunks, never whole documents:

```text
SYSTEM: You are a question-answering assistant for the Nordvale Robotics document set.
        Answer ONLY using the text inside the CONTEXT block. Do not use any outside knowledge.
        If the CONTEXT does not contain the answer, reply exactly:
        "I don't know based on the provided documents."
        Be concise. Some context passages may be irrelevant; ignore them.

USER:   CONTEXT:
        [1] (source: 01_employee_handbook.md#2)
        <chunk text>

        [2] (source: ...)
        <chunk text>

        QUESTION:
        <the question>
```

The ungrounded baseline sends only the question with a neutral system prompt ("You are a helpful assistant.
Answer the question concisely.") and never touches the vector store.

---

## Design decisions and justification

### Chunking: 500 characters, 100 overlap, structure-aware

| Choice | Reason |
|---|---|
| **500 characters (~100 words)** | Small enough that a chunk covers one topic, so its embedding is not diluted by unrelated text. Large enough to hold a complete policy rule. Also well inside MiniLM's ~256-token input limit, so nothing is silently truncated. |
| **100 characters (20%) overlap** | Prevents a fact at a chunk boundary from being separated from its context. Implemented as whole trailing sentences up to 100 characters. |
| **Split by structure first** | A Markdown `##` heading, a PDF page or an HTML `<h2>` section is the natural unit of meaning. Cutting at fixed offsets would split a rule like "27 days of leave" from its heading. |
| **Paragraph-aware splitting inside long sections** | Added after the first evaluation (see below): independent items such as FAQ entries must stay separate. |
| **`Document title > Section` prefix on every chunk** | Gives the embedding context and gives each citation a readable label. |

The corpus produces **36 chunks** (106 to 478 characters, mean 300; run `python -m src.chunking`).

**An honest note on overlap.** Every section in this corpus is shorter than 500 characters or splits cleanly at
paragraph boundaries, so the overlap rule **never actually triggers on these six documents**. I tested it
directly on a synthetic long paragraph (pieces of 455, 467, 471 and 176 characters, each carrying one whole
sentence of about 56 characters into the next piece), and it did trigger in an earlier version of the chunker
before paragraph-aware splitting was added. It would matter on long unstructured prose; it is implemented and
tested but not exercised by this data.

### Embedding model: local MiniLM over OpenAI `text-embedding-3-small`

| | all-MiniLM-L6-v2 (chosen) | OpenAI text-embedding-3-small |
|---|---|---|
| Cost | Free | Pay per token |
| Privacy | Documents never leave the machine | Text sent to an API |
| Setup | `pip install`, CPU is enough | API key and network |
| Quality | Good, but weaker on vocabulary mismatch | Generally higher |
| Speed here | 36 chunks embed in seconds on CPU | Network latency |

For a small private corpus and a no-cost requirement, local wins. The cost of that choice is visible in the
results: the dense retriever missed two questions (see [Retrieval evaluation](#retrieval-evaluation)), which the
re-ranker then fixed.

### Vector store: FAISS `IndexFlatIP`, persisted

Vectors are L2-normalised, so inner product equals cosine similarity. A flat (exact) index is the right choice
for 36 vectors; approximate indexes only pay off at far larger scale. The index (`faiss.index`), the chunk text
and metadata (`chunks.json`) and a fingerprint (`meta.json`) are saved in `index/` and **loaded, not rebuilt**, on
every later run. The fingerprint hashes the embedding model, chunk settings, chunker version and every
document's bytes, so a changed document or algorithm triggers an automatic rebuild.

*Windows note:* FAISS's C++ file writer cannot open paths containing non-ASCII characters (this project lives
under a Cyrillic folder name). The index is therefore serialised in memory and written with Python's `pathlib`.

### LLM: `llama3.2:3b` through Ollama

Free, local, and fast enough to run the 22+ calls of each evaluation in minutes on a laptop. The trade-off is a
small model that follows instructions imperfectly, which is why out-of-scope handling has two independent layers.

### Out-of-scope handling: two layers

1. **Similarity gate.** Chunks with cosine similarity below `MIN_SCORE = 0.25` are never shown to the LLM. If no
   chunk passes, the assistant answers "I don't know" without calling the LLM at all.
2. **Prompt instruction.** If chunks pass but do not contain the answer, the system prompt tells the model to
   reply with the fixed refusal sentence.

The gate alone is not enough (two of the four out-of-scope test questions pass it), and the prompt alone is
unreliable for a 3B model, so both are used. See [Out-of-scope results](#out-of-scope-questions).

### Citations

Every answer lists the chunk ids and sections that were injected into the prompt, with their similarity scores.
The list is built by the code from the retrieved chunks, **not** written by the LLM, because a 3B model cites
unreliably. A refused answer shows no sources. Limitation: the list shows what the model *saw*, not what it
*used* (see limitations).

---

## Results

All numbers below come from the scripts in `eval/`, run on the final pipeline (36 chunks, re-ranking on,
`k=4`, `MIN_SCORE=0.25`, temperature 0). Raw outputs: `eval/*_results.md` and `eval/*_results.json`.

### Grounding proof: WITH vs WITHOUT retrieval

Nine questions, each answered twice: through the full pipeline, and by the LLM alone with the vector store
switched off. "Fact present" is a case-insensitive check for the ground-truth value in the answer.

| # | Question | WITH retrieval | Chunks shown as sources | WITHOUT retrieval (LLM alone) |
|---|---|---|---|---|
| 1 | How many days of annual leave do full-time employees get? | Full-time employees receive **27** days of paid annual leave per calendar year. | handbook#2, #3, #4, #5 | The number of annual leave days can vary depending on the country, state, or organization. In the United States, the Fair Labor Standards Act (FLSA) requires a minimum of 10 paid annual leave days for full-time employees. *(This is a hallucination: the FLSA does not require paid leave.)* |
| 2 | How long does the NV-300 battery last on a full charge? | The battery runtime is **7.5 hours** of continuous operation. | manual#6, #2, #3, #5 | I don't have information on the NV-300 battery. Can you provide more context or details about the NV-300? |
| 3 | How often must passwords be rotated? | Passwords must be rotated every **83 days**. | policy#2, #7, #3 | The frequency of password rotation varies, but most experts recommend: changing passwords every 60-90 days, using a password manager... |
| 4 | What does error code E58 mean? | Error code E58 indicates that the **battery temperature is too high**. | manual#4 | I don't have specific information on error code E58. Could you please provide more context...? |
| 5 | Who is the CISO? | **Henrik Solberg.** | policy#1 | The Chief Information Security Officer (CISO) is a senior executive responsible for overseeing and implementing an organization's information security strategy... *(generic definition, no name)* |
| 6 | Who founded Nordvale Robotics? | **Astrid Lindqvist and Tomas Reinholt**, two former marine-engineering researchers, founded Nordvale Robotics in 2017. | faq#1, handbook#1, faq#3, faq#5.3 | I couldn't find any information on Nordvale Robotics. |
| 7 | How many weeks of paid parental leave do primary caregivers get? | Primary caregivers receive **22 weeks** of fully paid parental leave. | handbook#4, #2, #3 | In the United States, the amount of paid parental leave varies by state. Some states offer paid family leave, while others have unpaid leave policies. |
| 8 | How long does the initial grid calibration of the NV-300 take? *(answer is in the **PDF**)* | The initial grid calibration of the NV-300 takes **40 minutes**. | quickstart.pdf#1, manual#3, #6, #2 | I don't have information on the NV-300. |
| 9 | How much is the relocation package for new hires? *(answer is in the **HTML page**)* | The relocation package for new hires who move more than 100 km is **40,000 NOK**, and the company also pays for 60 days of temporary housing. | careers.html#3, handbook#7, careers.html#4, handbook#6 | I don't have that information. I'd be happy to help you find it, though. Can you please provide more context or check your job offer letter? |

**Ground-truth fact present WITH retrieval: 9/9. WITHOUT retrieval: 0/9.** All 9 answers changed when retrieval
was disabled, and all 9 are correct only because of retrieval.

What the WITHOUT column shows is genuine parametric-only behaviour, in two failure modes: **confident generic
answers** that sound plausible but are wrong or irrelevant (rows 1, 3, 5, 7), and **honest "I don't know"** (rows
2, 4, 6, 8, 9). Neither contains the real value, because the documents are fictional.

*History:* the first run of this proof (28 chunks, dense retrieval only, 7 questions) scored 6/7 vs 0/7. The one
miss is analysed under [limitations](#known-limitations-and-failures).

### Out-of-scope questions

| # | Question | Answer WITH retrieval | Stopped by | LLM alone, for contrast |
|---|---|---|---|---|
| 1 | What is the CEO's salary? | I don't know based on the provided documents. | similarity gate | Generic remark that CEO salaries vary |
| 2 | Who won the 2022 FIFA World Cup? | I don't know based on the provided documents. | similarity gate | "Argentina won the 2022 FIFA World Cup, defeating France 4-2 in a penalty shootout..." |
| 3 | What is the NV-300's price? | I don't know based on the provided documents. | **LLM refusal** (chunks passed the gate) | I don't have information on the NV-300's price. |
| 4 | What is Nordvale's policy on bringing pets to the office? | I don't know based on the provided documents. | **LLM refusal** (chunks passed the gate) | I couldn't find any information on Nordvale's policy... |

**Correctly declined: 4/4**, and both layers were genuinely needed: the gate stopped rows 1 and 2, while rows 3
and 4 share vocabulary with the documents, passed the gate, and were stopped only by the prompt. (Row 2 also
shows the assistant is restricted to the documents: the LLM alone knows the World Cup winner, the RAG system
deliberately does not answer.)

### Anti-cheat: retrieval must gate the answer

`python -m eval.anticheat` runs three tests. **Verdict on the final pipeline: all three PASS.**

| Test | What it does | Why it cannot be passed by a pipeline that ignores retrieval |
|---|---|---|
| **A. Call counting** | Wraps the retrieval function. The vector store must be queried exactly once per question with retrieval ON and zero times OFF; answers must differ; at least 5 questions must contain the ground-truth fact only with retrieval. | Counts real calls, not claims. |
| **B. Counterfactual context** | Edits a fact inside the retrieved chunk (27 → 41 days, 83 → 45 days, 22 → 30 weeks, Henrik Solberg → Karl Ottesen) and checks that the answer follows the **edited** text and not the original. | The documents are fictional and the edited values appear nowhere else, so an answer containing "41" can only have been built from the retrieved context. |
| **C. Empty store** | Retrieval returns nothing; the assistant must decline. | Shows nothing is answerable without context. (This exercises the gate path, which refuses without calling the LLM; the model-level refusal evidence is rows 3 and 4 above.) |

**Final-run figures** (full tables in `eval/anticheat_results.md`):

- **Test A:** across all 9 grounding questions the vector store was queried exactly once with retrieval ON and
  never with it OFF. The ground-truth fact appeared **only with retrieval in 9 of 9 questions** (the pass
  threshold is 5), and every answer differed between the two modes.
- **Test B:** the answer followed the edited context in **4 of 4** cases, for example *"Full-time employees
  receive 41 days of paid annual leave per calendar year."* and *"Karl Ottesen."* Neither value exists in the
  real documents or in the model's training data.
- **Test C:** with an empty store the assistant declined in **3 of 3** cases.

For comparison, the earlier run before the bonus features (28 to 30 chunks, dense retrieval, 7 questions) passed
the same three tests, but test A found the fact only with retrieval in 6 of 7 questions; the miss was the
battery-runtime question described under [limitations](#known-limitations-and-failures).

### Retrieval evaluation

Retrieval quality is measured **separately from generation**: no LLM is involved. Each of the 14 labeled
questions has exactly one chunk that contains the answer; the script ranks all chunks and records where the
expected one lands. The first 10 are the core set (four documents); 4 more were added for the PDF and the web
page.

| # | Question | Expected chunk | Dense rank | + Rerank rank |
|---|---|---|---|---|
| 1 | How much can I spend on a hotel per night in Norway? | handbook#6 | 1 | 1 |
| 2 | How many sick days can I take without a doctor's note? | handbook#3 | 1 | 1 |
| 3 | Which days am I required to be in the office? | handbook#5 | 1 | 1 |
| 4 | What is the top speed of the NV-300 when it is loaded? | manual#2 | 1 | 1 |
| 5 | How long is the warranty on the NV-300? | manual#6 | 1 | 1 |
| 6 | What should I do if I lose my security key? | policy#3 | 1 | 1 |
| 7 | How long are backups kept? | policy#7 | 1 | 1 |
| 8 | How large was the Series B funding round? | faq#3 | 1 | 1 |
| 9 | What are the customer support hours? | faq#5.1 | **6** | **1** |
| 10 | How long does the NV-300 run on one battery charge? | manual#2 | **3** | **1** |
| 11 | How long does the initial grid calibration take? *(PDF)* | quickstart.pdf#1 | 1 | 1 |
| 12 | Which port does the fleet controller use? *(PDF)* | quickstart.pdf#2 | 1 | 1 |
| 13 | How much is the relocation package for new hires? *(HTML)* | careers.html#3 | 1 | 1 |
| 14 | How many weeks does the summer internship last? *(HTML)* | careers.html#4 | 1 | 1 |

| Pipeline | Questions | hit@1 | hit@2 | hit@3 | **hit@4** | hit@5 | MRR |
|---|---|---|---|---|---|---|---|
| Dense only | core 10 | 80% | 80% | 90% | **90%** | 90% | 0.85 |
| Dense + re-rank | core 10 | 100% | 100% | 100% | **100%** | 100% | 1.00 |
| Dense only | all 14 | 86% | 86% | 93% | 93% | 93% | 0.89 |
| Dense + re-rank | all 14 | 100% | 100% | 100% | 100% | 100% | 1.00 |

**Headline: hit-rate@4 = 90% with dense retrieval alone, 100% with re-ranking** (this system runs with
re-ranking on). The similarity gate check: all 14 expected chunks score at least 0.25, so none is wrongly
blocked (lowest: 0.274); of the four out-of-scope questions, two score above the gate (0.49 and 0.462).

**How the pipeline evolved, with evidence at each step** (core 10 questions):

| Stage | Chunks | hit@1 | hit@4 | MRR | Support-hours rank | Battery rank | Expected chunks passing gate |
|---|---|---|---|---|---|---|---|
| 1. Sentence-packing chunker, dense | 28 | 80% | 90% | 0.84 | 15 | 3 | 9/10 |
| 2. Paragraph-aware chunker, dense | 30 | 80% | 90% | 0.85 | 6 | 3 | 10/10 |
| 3. + PDF and HTML documents, dense | 36 | 80% | 90% | 0.85 | 6 | 3 | 14/14 |
| 4. + cross-encoder re-ranking | 36 | **100%** | **100%** | **1.00** | **1** | **1** | 14/14 |

Stage 1 → 2 came from reading a failure: the support-hours chunk was a 532-character blob holding four unrelated
FAQ entries, so its embedding matched none of them well. Splitting at paragraph boundaries raised its score
from 0.179 to 0.274 but not enough to enter the top 4. Stage 4 fixed both remaining misses.

---

## Bonus features

| Bonus | Status | Where | Evidence |
|---|---|---|---|
| **Re-ranking** after initial retrieval | Done | `src/rerank.py`, `src/retrieve.py` | hit@4 90% → 100%, MRR 0.85 → 1.00; both failing questions now rank first, no regressions on the other 12 |
| **Multiple formats** in one index | Done: Markdown, plain text, PDF, HTML files, and live web URLs | `src/loaders.py`, `config.WEB_URLS` | PDF and HTML questions answered correctly (grounding rows 8, 9; retrieval rows 11 to 14). The URL loader was tested against a local web server. |
| **Conversation memory** | Done | `src/chat.py` | Follow-ups are rewritten to standalone questions using the last 3 turns; see screenshot |
| **Chat UI** | Done: Gradio | `app.py` | Checkboxes for retrieval and re-ranking, a `k` slider, sources shown under each answer |

![With retrieval switched off, the same question gets a generic answer and no sources](docs/ui_retrieval_off.png)

*Design notes.* The re-ranker only re-orders the dense top-10 candidates; the `MIN_SCORE` gate still uses the
dense cosine score, so the threshold means the same thing with and without re-ranking. Memory works by
"query condensation": a follow-up such as *"And for secondary caregivers?"* is useless to a vector search, so
the LLM first rewrites it using the recent conversation (the screenshot above shows the rewrite under "Searched
as"). To index web pages, put their URLs in `WEB_URLS` in `src/config.py` and run `python -m src.index --rebuild`.

---

## Known limitations and failures

These are things I found while evaluating, not hypotheticals.

1. **A retrieval hit can still be a generation failure.** In the first grounding run, "How long does the NV-300
   battery last on a full charge?" was answered "the full charge time is 95 minutes". The correct chunk was in
   the context, but the 3B model picked the adjacent "charge time" line instead of "battery runtime". This is
   the case that shows why retrieval and generation are evaluated separately. In the final run the answer is
   correct (7.5 hours), most likely because the context order changed, but I cannot prove that cause, and a
   3B model should be treated as sensitive to small prompt changes.
2. **Dense retrieval has a vocabulary-mismatch weakness.** "Customer support hours" ranked the right chunk 6th
   because the FAQ writes the hours as "07:00 to 19:00" while the handbook's "Working Hours" section contains
   the word "hours". Re-ranking fixed it; this explanation is my hypothesis, supported by the scores but not proven.
3. **The similarity gate is not reliable alone.** It blocks unrelated questions but passes related-sounding
   unanswerable ones (price, pets). The prompt-level refusal caught both in testing; neither layer alone would.
4. **Citations over-report.** The sources shown are everything injected into the prompt, so a correct answer may
   list two or three irrelevant chunks next to the one it used (visible in grounding rows 1, 2, 6, 8, 9).
5. **The memory rewriter is imperfect.** Once a conversation has history, it sometimes rewrites an already
   standalone question ("...primary caregivers **get**?" became "...**receive**?" in the screenshot). Harmless
   there, but a 3B model could mis-resolve a reference.
6. **Small evaluation.** 14 labeled retrieval questions and 9 grounding questions on a 36-chunk corpus is enough
   to demonstrate the method, not to claim general accuracy. A tiny corpus also makes retrieval easy. Re-ranking
   was added because of two of those 14 questions, so the 100% is partly "tested on the cases that motivated
   it"; the reassuring part is that the other 12 stayed at rank 1.
7. **The pipeline was tuned after seeing evaluation results** (chunker change, re-ranker). Both changes are
   reported with before/after numbers above, but the labeled set is no longer a fully untouched test set.
8. **Crude fact checks.** "Fact present" is substring matching, and "answers changed" (similarity < 0.9) is a
   weak signal because any two LLM outputs differ in wording; the correctness flip (9/9 vs 0/9) is the real
   evidence. Results come from a single deterministic run at temperature 0, with no repeated-run variance.
9. **Format limits.** PDF extraction joins wrapped lines and keeps list items separate, but a PDF whose headings
   are not list-marked would have headings merged into the following text; scanned PDFs (needing OCR) are not
   supported. Live web pages are fingerprinted by URL only, so use `--rebuild` after a page changes.
10. **Fictional corpus by design.** This makes the grounding proof airtight, but it also means the system has not
    been tested on messy real-world documents.

---

## Requirement checklist

| Requirement | Where it is met |
|---|---|
| Chunking with stated, justified size/overlap | `src/chunking.py`, [Chunking](#chunking-500-characters-100-overlap-structure-aware) |
| Embeddings in FAISS, index persisted to disk | `src/index.py`, `index/`; loaded not rebuilt (fingerprinted) |
| Top-k retrieval, k configurable | `retrieve(query, k=...)`, `config.TOP_K`, `-k` flag, UI slider |
| Grounded prompt, context separate from question | [How it works](#how-it-works), `GROUNDED_SYSTEM` / `GROUNDED_USER` in `src/generate.py` |
| Grounding proof, 5+ questions, genuinely different | [9 questions, 9/9 vs 0/9](#grounding-proof-with-vs-without-retrieval); raw outputs in `eval/grounding_results.json` |
| Out-of-scope handling, 2+ questions | [4/4 declined](#out-of-scope-questions) |
| Retrieval evaluation, 10 labeled pairs, hit-rate | [14 pairs, hit@4 90% dense / 100% re-ranked](#retrieval-evaluation) |
| Source citation on every answer | Chunk ids, sections and scores shown by the CLI and the UI |
| Anti-cheat: retrieval gates the answer | [Three tests, all pass](#anti-cheat-retrieval-must-gate-the-answer) |
| Embedding model choice stated | [MiniLM vs OpenAI trade-off](#embedding-model-local-minilm-over-openai-text-embedding-3-small) |
| FAISS, an LLM, Python from scratch | FAISS, Ollama `llama3.2:3b`, no LangChain |
| Bonus: re-ranking, multi-format, memory, UI | [All four done](#bonus-features) |

---

## Project structure

```
rag-assistant/
├── app.py                      Gradio chat UI
├── requirements.txt
├── data/docs/                  the document set (4 .md, 1 .pdf, 1 .html)
├── index/                      persisted FAISS index + chunks.json + meta.json (fingerprint)
├── docs/                       UI screenshots used in this README
├── src/
│   ├── config.py               every tunable setting in one place
│   ├── loaders.py              Markdown / text / PDF / HTML / URL -> sections
│   ├── chunking.py             structure-aware chunking + corpus fingerprint
│   ├── index.py                embed, build and load the FAISS index
│   ├── rerank.py               cross-encoder re-ranking
│   ├── retrieve.py             top-k retrieval (dense, optional re-rank)
│   ├── generate.py             grounded and ungrounded prompts, similarity gate, citations
│   └── chat.py                 conversation memory and reply formatting
└── eval/
    ├── retrieval_eval.py       hit-rate@k and MRR, dense vs re-ranked, gate check
    ├── grounding_proof.py      WITH vs WITHOUT retrieval, out-of-scope questions
    ├── anticheat.py            call counting, counterfactual context, empty store
    └── *_results.md / .json    outputs of the scripts above (plus *_baseline / *_before_bonus snapshots)
```