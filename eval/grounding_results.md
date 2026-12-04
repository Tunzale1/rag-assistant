# Grounding proof

LLM `llama3.2:3b` (temperature 0), embeddings `sentence-transformers/all-MiniLM-L6-v2`, k=4, min_score=0.25. Generated 2026-12-04T15:51:38.

## In-scope questions: WITH vs WITHOUT retrieval

| # | Question | WITH retrieval | Sources | WITHOUT retrieval (LLM alone) | Fact in WITH? | Fact in WITHOUT? |
|---|---|---|---|---|---|---|
| 1 | How many days of annual leave do full-time employees get? | Full-time employees receive 27 days of paid annual leave per calendar year. | 01_employee_handbook.md#2, 01_employee_handbook.md#3, 01_employee_handbook.md#4, 01_employee_handbook.md#5 | The number of annual leave days can vary depending on the country, state, or employer. In the United States, the Fair Labor Standards Act (FLSA) requires a minimum of 10 paid annual leave days for full-time employees. | yes | NO |
| 2 | How long does the NV-300 battery last on a full charge? | According to [3] (source: 02_nv300_product_manual.md#2), the full charge time is 95 minutes using the SkarvDock charger. | 02_nv300_product_manual.md#6, 02_nv300_product_manual.md#3, 02_nv300_product_manual.md#2, 03_it_security_policy.md#7 | I don't have information on the NV-300 battery. Can you provide more context or details about the NV-300? | NO | NO |
| 3 | How often must passwords be rotated? | Passwords must be rotated every 83 days. | 03_it_security_policy.md#2, 03_it_security_policy.md#3, 03_it_security_policy.md#7, 03_it_security_policy.md#4 | The frequency of password rotation varies, but most experts recommend: * Changing passwords every 60-90 days * Using a password manager to generate and store unique, complex passwords * Avoiding the use of the same password across multiple accounts * Implementing a password rotation policy that alig... | yes | NO |
| 4 | What does error code E58 mean? | Error code E58 indicates that the battery temperature is too high. | 02_nv300_product_manual.md#4 | I don't have specific information on error code E58. Could you please provide more context or details about the error, such as the software or system it's related to? | yes | NO |
| 5 | Who is the CISO? | Henrik Solberg. | 03_it_security_policy.md#1 | The Chief Information Security Officer (CISO) is a senior executive responsible for overseeing and implementing an organization's information security strategy, policies, and procedures to protect its information assets. | yes | NO |
| 6 | Who founded Nordvale Robotics? | Astrid Lindqvist and Tomas Reinholt, two former marine-engineering researchers, founded Nordvale Robotics in 2017. | 04_company_history_faq.md#1, 01_employee_handbook.md#1, 04_company_history_faq.md#2, 04_company_history_faq.md#4 | I couldn't find any information on Nordvale Robotics. | yes | NO |
| 7 | How many weeks of paid parental leave do primary caregivers get? | Primary caregivers receive 22 weeks of fully paid parental leave. | 01_employee_handbook.md#4, 01_employee_handbook.md#2, 01_employee_handbook.md#3, 01_employee_handbook.md#7 | In the United States, the amount of paid parental leave varies by state. Some states offer paid family leave, while others have unpaid leave policies. | yes | NO |

**Ground-truth fact present with retrieval: 6/7. Without retrieval: 0/7.**  
Answers that changed when retrieval was disabled (text similarity < 0.9): 7/7.  
Questions answered correctly ONLY because of retrieval: 6/7.

## Out-of-scope questions (not in the documents)

| # | Question | WITH retrieval | Declined? | Stopped by | WITHOUT retrieval (LLM alone) |
|---|---|---|---|---|---|
| 1 | What is the CEO's salary? | I don't know based on the provided documents. | yes | similarity gate | I don't have real-time information on specific CEO salaries. However, I can tell you that the CEO salary can vary widely depending on the company, industry, and location. |
| 2 | Who won the 2022 FIFA World Cup? | I don't know based on the provided documents. | yes | similarity gate | Argentina won the 2022 FIFA World Cup, defeating France 4-2 in a penalty shootout after the match ended 3-3 after extra time. |
| 3 | What is the NV-300's price? | I don't know based on the provided documents. | yes | LLM refusal | I don't have information on the NV-300's price. |
| 4 | What is Nordvale's policy on bringing pets to the office? | I don't know based on the provided documents. | yes | LLM refusal | I couldn't find any information on Nordvale's policy on bringing pets to the office. |

**Correctly declined with retrieval: 4/4.**
