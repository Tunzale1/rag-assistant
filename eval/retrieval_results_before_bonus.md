# Retrieval evaluation

Embedding model `sentence-transformers/all-MiniLM-L6-v2`, 10 labeled questions, headline k=4, min_score=0.25.

| # | Question | Expected chunk | Rank of expected | Score | Top-1 returned |
|---|---|---|---|---|---|
| 1 | How much can I spend on a hotel per night in Norway? | 01_employee_handbook.md#6 | 1 | 0.596 | 01_employee_handbook.md#6 (0.596) |
| 2 | How many sick days can I take without a doctor's note? | 01_employee_handbook.md#3 | 1 | 0.504 | 01_employee_handbook.md#3 (0.504) |
| 3 | Which days am I required to be in the office? | 01_employee_handbook.md#5 | 1 | 0.368 | 01_employee_handbook.md#5 (0.368) |
| 4 | What is the top speed of the NV-300 when it is loaded? | 02_nv300_product_manual.md#2 | 1 | 0.469 | 02_nv300_product_manual.md#2 (0.469) |
| 5 | How long is the warranty on the NV-300? | 02_nv300_product_manual.md#6 | 1 | 0.733 | 02_nv300_product_manual.md#6 (0.733) |
| 6 | What should I do if I lose my security key? | 03_it_security_policy.md#3 | 1 | 0.355 | 03_it_security_policy.md#3 (0.355) |
| 7 | How long are backups kept? | 03_it_security_policy.md#7 | 1 | 0.648 | 03_it_security_policy.md#7 (0.648) |
| 8 | How large was the Series B funding round? | 04_company_history_faq.md#3 | 1 | 0.464 | 04_company_history_faq.md#3 (0.464) |
| 9 | What are the customer support hours? | 04_company_history_faq.md#5.1 | 6 (miss at k=1) | 0.274 | 01_employee_handbook.md#8 (0.466) |
| 10 | How long does the NV-300 run on one battery charge? | 02_nv300_product_manual.md#2 | 3 (miss at k=1) | 0.455 | 02_nv300_product_manual.md#3 (0.538) |

## Hit-rate

| k | hit-rate@k |
|---|---|
| 1 | 80% (8/10) |
| 2 | 80% (8/10) |
| 3 | 90% (9/10) |
| 4 | 90% (9/10) |
| 5 | 90% (9/10) |

**Headline: hit-rate@4 = 90%.** MRR = 0.85.

## Similarity threshold check

- Expected chunk scored >= 0.25 (would pass the gate): 10/10
- Lowest expected-chunk score: 0.274

| Out-of-scope question | Top-1 score | Passes gate? |
|---|---|---|
| What is the CEO's salary? | 0.225 | no |
| Who won the 2022 FIFA World Cup? | 0.157 | no |
| What is the NV-300's price? | 0.49 | yes |
| What is Nordvale's policy on bringing pets to the office? | 0.462 | yes |
