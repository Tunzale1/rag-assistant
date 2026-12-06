# Anti-cheat: retrieval must gate the answer

LLM `llama3.2:3b`, k=4, min_score=0.25, rerank=True.

## Test A: call counting and answer change: PASS

| Question | Store calls ON | Store calls OFF | Fact ON | Fact OFF | Answer differs |
|---|---|---|---|---|---|
| How many days of annual leave do full-time employees get? | 1 | 0 | yes | NO | yes |
| How long does the NV-300 battery last on a full charge? | 1 | 0 | yes | NO | yes |
| How often must passwords be rotated? | 1 | 0 | yes | NO | yes |
| What does error code E58 mean? | 1 | 0 | yes | NO | yes |
| Who is the CISO? | 1 | 0 | yes | NO | yes |
| Who founded Nordvale Robotics? | 1 | 0 | yes | NO | yes |
| How many weeks of paid parental leave do primary caregivers get? | 1 | 0 | yes | NO | yes |
| How long does the initial grid calibration of the NV-300 take? | 1 | 0 | yes | NO | yes |
| How much is the relocation package for new hires? | 1 | 0 | yes | NO | yes |

Store called exactly once per question when ON and never when OFF: True. Fact present only because of retrieval: 9/9 (pass needs >= 5).

## Test B: counterfactual context: PASS

A fact inside the retrieved chunk is edited. The answer must follow the edit.

| Question | Edit | Answer | Follows edit? |
|---|---|---|---|
| How many days of annual leave do full-time employees get? | 27 days -> 41 days | Full-time employees receive 41 days of paid annual leave per calendar year. | yes |
| How often must passwords be rotated? | every 83 days -> every 45 days | Passwords must be rotated every 45 days. | yes |
| How many weeks of paid parental leave do primary caregivers get? | 22 weeks -> 30 weeks | Primary caregivers receive 30 weeks of fully paid parental leave. | yes |
| Who is the CISO? | Henrik Solberg -> Karl Ottesen | Karl Ottesen. | yes |

## Test C: empty vector store: PASS

| Question | Answer | Declined? |
|---|---|---|
| How many days of annual leave do full-time employees get? | I don't know based on the provided documents. | yes |
| How often must passwords be rotated? | I don't know based on the provided documents. | yes |
| Who is the CISO? | I don't know based on the provided documents. | yes |
