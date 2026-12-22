# Zippto Night Owl

**Should Zippto expand midnight delivery?** Across 29,343 night orders, contribution averaged **−₹21.52 per order** after fixed costs. All four cities lost money overnight. Bengaluru came closest to break-even at −₹1.77. Pause expansion and test smaller overnight operations where losses are largest.

India AI Open · Data Analyst (Build) · Pooja

[One-page CFO memo](reports/CFO-memo.pdf) · [Analysis report](reports/Night-Owl-report.pdf) · [12 answers with SQL](reports/Zippto-answers.md) · [AI verification log](AI_USAGE_LOG.md)

## Explore the evidence

| Page | What to check |
|---|---|
| Overview | Select Night for 29,343 orders and 85.72% repeat customers. Filter by city, week and experiment group. Open the SQL tab for fixed question periods. |
| Unit economics | Follow the waterfall from goods margin to contribution. The model charges all 896 scheduled store-nights. |
| Experiment | Compare all 42,000 assigned users, including those who never ordered. The waiver lifted orders per user by 14.85% while reducing contribution before store costs by ₹12.48 per assigned user. |
| Daytime behaviour | Compare pre-launch and post-launch daytime orders. Self-selected night buyers do not establish a causal effect. |
| Night forecast | Compare three baselines. Only eight historical weeks and one four-week validation window are available. |
| Data quality | Trace 340,249 raw rows to 316,981 delivered orders. |
| Ask the data | Try “Night margin in Hyderabad”, “What about Mumbai?” or “night forecast”. Local text matching selects fixed SQL templates. Check the displayed scope. |

## Run with Python 3.12

From the repository root in a virtual environment, run the following commands. Windows users can also run start.bat.

```sh
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

The app reads data/source.zip when present. Otherwise dataset.py fetches the official v1.1 archive from the competition URL, verifies the SHA-256 digest and caches it in temporary storage. A cold start requires network access when the local file is absent. No API key is required.

## Reproduce and test

Run each command from the project root. The analysis regenerates the SQL and answer table.

```sh
python analysis.py
python check.py
python check_pages.py
python check_chat.py
```

The data span 3 August through 22 November 2026. Launch began on 28 September. Night is midnight up to 04:00 IST, excluding 04:00. Refunds reduce net GMV. Revenue follows the cost sheet formula of 22% of discounted GMV plus delivery fees. Deduct hourly rider cost, packaging and nightly store costs to obtain contribution. The fee experiment cannot establish the incremental effect of opening at night.
