# Retrieval evaluation

Embeddings `sentence-transformers/all-MiniLM-L6-v2`; re-ranker `cross-encoder/ms-marco-MiniLM-L-6-v2` over the dense top-10. 14 labeled questions (10 core + 4 added for PDF/HTML). Headline k=4, min_score=0.25.

## Per question: rank of the expected chunk (1 = best)

| # | Question | Expected chunk | Dense rank | Rerank rank | Dense top-1 |
|---|---|---|---|---|---|
| 1 | How much can I spend on a hotel per night in Norway? | 01_employee_handbook.md#6 | 1 | 1 | 01_employee_handbook.md#6 (0.596) |
| 2 | How many sick days can I take without a doctor's note? | 01_employee_handbook.md#3 | 1 | 1 | 01_employee_handbook.md#3 (0.504) |
| 3 | Which days am I required to be in the office? | 01_employee_handbook.md#5 | 1 | 1 | 01_employee_handbook.md#5 (0.368) |
| 4 | What is the top speed of the NV-300 when it is loaded? | 02_nv300_product_manual.md#2 | 1 | 1 | 02_nv300_product_manual.md#2 (0.469) |
| 5 | How long is the warranty on the NV-300? | 02_nv300_product_manual.md#6 | 1 | 1 | 02_nv300_product_manual.md#6 (0.733) |
| 6 | What should I do if I lose my security key? | 03_it_security_policy.md#3 | 1 | 1 | 03_it_security_policy.md#3 (0.355) |
| 7 | How long are backups kept? | 03_it_security_policy.md#7 | 1 | 1 | 03_it_security_policy.md#7 (0.648) |
| 8 | How large was the Series B funding round? | 04_company_history_faq.md#3 | 1 | 1 | 04_company_history_faq.md#3 (0.464) |
| 9 | What are the customer support hours? | 04_company_history_faq.md#5.1 | 6 | 1 | 01_employee_handbook.md#8 (0.466) |
| 10 | How long does the NV-300 run on one battery charge? | 02_nv300_product_manual.md#2 | 3 | 1 | 02_nv300_product_manual.md#3 (0.538) |
| 11 | How long does the initial grid calibration take? | 05_nv300_quickstart.pdf#1 | 1 | 1 | 05_nv300_quickstart.pdf#1 (0.371) |
| 12 | Which port does the fleet controller use? | 05_nv300_quickstart.pdf#2 | 1 | 1 | 05_nv300_quickstart.pdf#2 (0.286) |
| 13 | How much is the relocation package for new hires? | 06_careers_page.html#3 | 1 | 1 | 06_careers_page.html#3 (0.583) |
| 14 | How many weeks does the summer internship last? | 06_careers_page.html#4 | 1 | 1 | 06_careers_page.html#4 (0.652) |

## Hit-rate@k and MRR

| Pipeline | Questions | hit@1 | hit@2 | hit@3 | hit@4 | hit@5 | MRR |
|---|---|---|---|---|---|---|---|
| dense | core (10) | 80% | 80% | 90% | 90% | 90% | 0.85 |
| dense+rerank | core (10) | 100% | 100% | 100% | 100% | 100% | 1.00 |
| dense | formats (4) | 100% | 100% | 100% | 100% | 100% | 1.00 |
| dense+rerank | formats (4) | 100% | 100% | 100% | 100% | 100% | 1.00 |
| dense | all (14) | 86% | 86% | 93% | 93% | 93% | 0.89 |
| dense+rerank | all (14) | 100% | 100% | 100% | 100% | 100% | 1.00 |

**Headline (core 10, k=4): dense hit-rate 90% vs dense+rerank 100%.**

## Similarity gate check (dense cosine scores)

- Expected chunk scored >= 0.25 (passes the gate): 14/14
- Lowest expected-chunk score: 0.274

| Out-of-scope question | Top-1 score | Passes gate? |
|---|---|---|
| What is the CEO's salary? | 0.234 | no |
| Who won the 2022 FIFA World Cup? | 0.157 | no |
| What is the NV-300's price? | 0.49 | yes |
| What is Nordvale's policy on bringing pets to the office? | 0.462 | yes |
