\# Clinical Trial Matching AI Agent
[![Open in Streamlit](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://clinical-trial-matching-ai-agent-23tfwhc2jxymhqjo5jmyqy.streamlit.app/)



A live, interactive Streamlit application that takes a synthetic patient profile, queries the \*\*ClinicalTrials.gov REST API v2\*\* for actively recruiting trials, ranks the top 5 matches by eligibility criteria, and generates plain-English explanations for each match.



\## Architecture

1\. \*\*Patient Intake (UI):\*\* Captures synthetic profile attributes (condition, age, sex, location, clinical keywords).

2\. \*\*Live Retrieval Layer:\*\* Queries `https://clinicaltrials.gov/api/v2/studies` filtered to `RECRUITING` status (no API key required).

3\. \*\*Eligibility Scoring \& Ranking Engine:\*\* Scores trials on a 100-point rubric across age window (30), sex eligibility (20), condition alignment (25), clinical keyword matches in eligibility text (15), and site location (10).

4\. \*\*Plain-English Explainer:\*\* Surfaces clear match justifications, exclusion/verification flags, sponsor metadata, and direct NCT registry links.



\## Benchmark Results (20 Synthetic Cases)

Evaluated live against ClinicalTrials.gov API v2 across 20 synthetic profiles spanning Oncology, Cardiology, Endocrinology, Neurology, Pulmonology, Rheumatology, Gastroenterology, Nephrology, Psychiatry, Dermatology, Hematology, and Infectious Disease (`eval/benchmark\_results.csv`).



| Metric | Result |

|---|---|

| \*\*Top-1 Eligibility Match Accuracy\*\* | \*\*20 / 20 (100.0%)\*\* |

| \*\*Top-5 Eligibility Match Accuracy\*\* | \*\*20 / 20 (100.0%)\*\* |

| \*\*Cases Scoring 100/100 (Top-1)\*\* | 16 / 20 |

| \*\*Cases Scoring 93/100 (Top-1)\*\* | 4 / 20 |



\## Run Locally

```bash

conda create -n trial\_agent python=3.11 -y

conda activate trial\_agent

pip install -r requirements.txt

streamlit run app.py



