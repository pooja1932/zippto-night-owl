# Zippto Night Owl

**Should Zippto expand midnight delivery?** Across **29,343 night orders** (00:00–03:59 IST, 28 Sep – 22 Nov 2026), contribution averaged **−₹21.52 per order** after fixed dark-store costs (**−₹6.32 lakh** total night loss). All four launch cities lost money overnight; Bengaluru came closest to break-even at **−₹1.77/order**, while Hyderabad lost the most at **−₹52.14/order**. **Recommendation: pause expansion, keep standard delivery fees as the default, and test smaller overnight footprints where losses are largest.**

**India AI Open — Round 2 · Data Analyst (Build) Track · Pooja Luhar**

[![Live Dashboard](https://img.shields.io/badge/Live%20Dashboard-Streamlit-65DECA?style=for-the-badge)](https://zippto-night-owl-web.streamlit.app/)
[![GitHub Repo](https://img.shields.io/badge/Source%20Code-GitHub-101B2E?style=for-the-badge)](https://github.com/pooja1932/zippto-night-owl)

**Key Deliverables:**
[Live Dashboard](https://zippto-night-owl-web.streamlit.app/) ·
[One-page CFO Memo (PDF)](reports/CFO-memo.pdf) ·
[7-page Analytical Report (PDF)](reports/Night-Owl-report.pdf) ·
[12 Answers & SQL](reports/Zippto-answers.md) ·
[Methodology](docs/METHODOLOGY.md) ·
[Data Dictionary](docs/DATA_DICTIONARY.md) ·
[Validation Report](docs/VALIDATION_REPORT.md) ·
[AI Usage Log](AI_USAGE_LOG.md)

---

## Business Problem & Objectives

Zippto launched midnight-to-04:00 IST grocery delivery across four cities (Bengaluru, Mumbai, Gurugram, Hyderabad) on **28 September 2026** alongside a randomized free-delivery experiment. Leadership needs an evidence-based decision on whether to expand overnight operations and keep blanket free delivery.

Objectives:
1. Clean 16 weeks of raw operational data (340,249 rows) into an auditable SQLite pipeline.
2. Answer all 12 competition business questions (Q1–Q12) with reproducible SQL.
3. Evaluate unit economics including hourly rider payouts, packaging, and fixed nightly store charges.
4. Measure the causal impact of the free-delivery waiver on orders, conversion, AOV, and contribution.
5. Deliver interactive decision tools, executive PDF reporting, and automated analytical validation.

---

## Executive Summary & Verified Findings

| Metric | Result | Source |
|---|---|---|
| Delivered orders (all 16 weeks) | **316,981** (from 340,249 raw rows) | Q1 |
| Post-launch delivered orders (28 Sep – 22 Nov 2026) | **173,726** (`29,343` Night · `144,383` Day) | Cleaning audit |
| Night share of post-launch orders | **16.8904%** | Q3 |
| Average order value (GMV) | Day **₹575.30** · Night **₹475.08** | Q4 |
| On-time delivery rate | Day **66.5840%** · Night **80.3122%** | Q5 |
| Contribution margin per order | Day **₹97.17** · Night **−₹21.52** | Q6 |
| Total night contribution (56 nights × 16 stores) | **−₹6,31,513** (after **₹20,60,800** fixed store cost) | Unit economics |
| Worst city (night contribution / order) | **Hyderabad −₹52.14** (Gurugram −₹50.65, Mumbai −₹9.41, Bengaluru −₹1.77) | Q7 |
| Night repeat customer rate | **85.7159%** (`85.72%` displayed) | Q8 |
| Refunded GMV rate | Day **1.8104%** · Night **2.7188%** | Q9 |
| Duplicate rows removed / raw UTC rows | **3,702** duplicates · **102,224** UTC rows (`17,710` Day/Night flips) | Q10, Q11 |
| Free-delivery experiment lift (Q12) | **+14.85%** (`0.746706` vs `0.650129` orders/user; unrounded `14.8549978%`) | Q12 |
| Experiment pre-store contribution change | **−₹12.48 / assigned user** (95% CI: `−₹14.16` to `−₹10.80`, `p < 0.001`) | Experiment |

---

## Technology Stack

| Layer | Choice | Why |
|---|---|---|
| Analytical SQL | Python stdlib `sqlite3` (in-memory) | Zero external DB setup; enforces unique indexes, views, and `PRAGMA query_only=ON`. |
| Data & stats | `pandas 2.2.3`, Python stdlib (`math`, `decimal`) | Lightweight tabular transformations, delta-method variance, and double-rounding protection. |
| Visualization | `plotly 6.3.0` | Interactive waterfalls, stacked/grouped bars, and chronological forecast charts. |
| Web app | `streamlit 1.68.0` | Rapid multi-page dashboard deployed directly to Streamlit Community Cloud with no API keys. |

---

## Architecture

```mermaid
flowchart LR
    A["data/source.zip (v1.1)<br/>or SHA-256 verified cache"] --> B["dataset.py"]
    B --> C["analysis.py<br/>In-memory SQLite"]
    C --> D["events -> clean -> launch<br/>fixed & margins views"]
    D --> E["audit_metrics.py"]
    D --> F["experiment.py"]
    D --> G["growth.py"]
    D --> H["ask_data.py<br/>TF-IDF + query_only=ON"]
    E --> I["Streamlit App (7 pages)<br/>app.py & pages/*.py"]
    F --> I
    G --> I
    H --> I
    C --> J["sql/00_setup.sql<br/>sql/q01–q12.sql"]
    C --> K["reports/Zippto-answers.md"]
    I --> L["Sidebar PDF downloads<br/>CFO-memo.pdf & Night-Owl-report.pdf"]
```

---

## Dataset & Cleaning Summary

The official **Zippto Night Owl v1.1** archive spans **3 August – 22 November 2026** (16 weeks; launch began **28 September 2026, 00:00 IST**). It contains `orders.csv`, `stores.csv`, `customers.csv`, `riders.csv`, `experiment_assignment.csv`, `cost_rider_by_hour.csv`, and `cost_sheet.json`. See [docs/DATA_DICTIONARY.md](docs/DATA_DICTIONARY.md) for every column, type, null count, and key relationship.

Raw rows (`340,249`) pass through six auditable steps in [analysis.py](analysis.py):
1. Canonicalize city spellings via `stores.csv` (`102,359` rows updated; preserves count).
2. Convert UTC (`Z`) timestamps to IST `+05:30` (`102,224` rows shifted; `17,710` crossed the 04:00 IST cutoff).
3. Deduplicate on normalized records (`3,702` repeat `order_id` rows collapsed → `336,547`).
4. Exclude test orders (`900` removed → `335,647`).
5. Exclude non-test cancellations (`8,661` removed → `326,986`).
6. Attach `-R` negative refund rows to parent orders (`10,005` matched → **316,981 delivered orders**).

---

## Contribution Margin & Experiment Summary

Full mathematical derivations and statistical rules live in [docs/METHODOLOGY.md](docs/METHODOLOGY.md).

- **Contribution margin:** Revenue follows the cost sheet (`22% × (GMV − discount) + delivery_fee`), minus hourly rider cost (`₹58` night, `₹42` shoulder, `₹34` daytime), `₹7` packaging, and nightly dark-store fixed costs (`16 enabled stores × 56 nights × ₹2,300 = ₹20,60,800`, including zero-order nights).
- **Free-delivery experiment (42,000 assigned users):** `control` (`20,902`) vs. `free_delivery` (`21,098`) passed SRM (`p = 0.339`) and pre-launch balance (`p = 0.826`). The waiver lifted night orders/user by **+14.85%** (`+0.097`, 95% CI `0.067` to `0.126`, `p < 0.001`), while conversion (`+0.35 pp`, `p = 0.377`) and AOV (`+₹0.99`, `p = 0.708`) intervals crossed zero. Pre-store contribution fell **−₹12.48/user** (`p < 0.001`), and the weekly order gap shrank from `+0.029` (week 1) to approximately zero (week 8).

---

## Official Requirements, Dashboard Pages & Bonus Features

### Mandatory Requirements (100 marks)

| ID | Requirement | Marks | Where to Verify |
|---|---|---|---|
| **M1** | Data Quality | 12 | `pages/2_Data_Quality.py`, `audit_metrics.py`, `analysis.py` — traces `340,249` raw rows to `316,981` delivered orders (`102,359` city fixes, `102,224` UTC→IST shifts, `3,702` duplicates, `900` tests, `8,661` cancellations, `10,005` refunds matched). |
| **M2** | Unit Economics | 18 | `pages/3_Unit_Economics.py`, `audit_metrics.py` — per-order waterfall and cost-sheet bridge (`22% × (GMV − discount) + delivery_fee − rider − ₹7 packaging`), including all `896` enabled store-nights (`16 × 56 × ₹2,300 = ₹20,60,800`). |
| **M3** | All 12 Business Questions with SQL | 20 | `sql/00_setup.sql`, `sql/q01.sql`–`q12.sql`, [reports/Zippto-answers.md](reports/Zippto-answers.md), [reports/Night-Owl-report.pdf](reports/Night-Owl-report.pdf) (pages 5–7), and Overview SQL tab. |
| **M4** | Experiment Analysis | 20 | `pages/1_Experiment.py`, `experiment.py` — all `42,000` assigned users, SRM check (`p = 0.339`), pre-launch balance (`p = 0.826`), delta-method AOV errors, 95% CIs, weekly novelty decay, and unrounded `+14.85%` lift. |
| **M5** | Interactive Dashboard | 12 | `app.py` (Overview) & multi-page navigation — KPI cards for **orders, GMV, AOV, margin per order, repeat rate, and on-time %**; interactive filters for **city, hour band, week, and experiment group**; **interactive drill-down** by City, Store, or Hour with CSV export and weekly/city charts. |
| **M6** | One-page CFO Memo | 10 | [reports/CFO-memo.pdf](reports/CFO-memo.pdf) (and page 1 of [reports/Night-Owl-report.pdf](reports/Night-Owl-report.pdf)) — **exactly one page** covering the **business decision** (pause expansion & keep standard delivery fees), **three pieces of evidence** (1: `₹6.32 lakh` overnight loss across `29,343` orders; 2: concentrated city losses led by Hyderabad `−₹52.14` and Gurugram `−₹50.65`; 3: free-delivery waiver lifted orders `14.85%` while cutting pre-store contribution `₹12.48`/user), and **risks & decision rule**. |
| **M7** | AI Judgment | 8 | [AI_USAGE_LOG.md](AI_USAGE_LOG.md) and `check_analytics.py` — genuine AI-assisted build history, detected errors (Q12 double rounding, chat test entrypoint, forecast chronology, duplicate chart key), and verification limits. |

### Bonus Features (+30 marks collectively)

| Bonus | Feature | Implementation |
|---|---|---|
| **Bonus 1** | Daytime ordering behaviour of night customers | `pages/4_Daytime_Behaviour.py`, `growth.py` — pre- vs. post-launch daytime order comparison across cohorts (descriptive) and randomized waiver arms (`+0.033`, 95% CI `−0.026` to `+0.091`). |
| **Bonus 2** | Four-week night demand forecasting | `pages/5_Night_Forecast.py`, `growth.py` — post-dataset forecast (**23 Nov – 20 Dec 2026**: `3,538/week`, **14,152 total**) selected by expanding-window rolling validation (`Last week`, MAE `37.21`). |
| **Bonus 3** | Ask-the-data conversational chatbot | `pages/6_Ask_the_Data.py`, `ask_data.py` — local, API-key-free analytics assistant using TF-IDF matching, contextual follow-ups, approved read-only SQLite templates (`PRAGMA query_only=ON`), and inline charts. |

---

## Project Structure

```text
zippto-night-owl/
├── app.py                     # Overview dashboard & Q1–Q12 SQL tab
├── analysis.py                # Core SQLite pipeline & SQL/Markdown generator
├── audit_metrics.py           # Cleaning ledger & city unit economics
├── experiment.py              # Randomized A/B test calculations
├── growth.py                  # Daytime spillover & rolling demand forecast
├── ask_data.py                # Local TF-IDF + read-only SQL assistant
├── dataset.py                 # Local-first loader with SHA-256 download cache
├── design.py                  # Theme, formatters, sidebar downloads, Plotly helpers
├── pages/
│   ├── 1_Experiment.py
│   ├── 2_Data_Quality.py
│   ├── 3_Unit_Economics.py
│   ├── 4_Daytime_Behaviour.py
│   ├── 5_Night_Forecast.py
│   └── 6_Ask_the_Data.py
├── sql/
│   ├── 00_setup.sql
│   └── q01.sql … q12.sql
├── reports/
│   ├── CFO-memo.pdf           # One-page executive memo
│   ├── Night-Owl-report.pdf   # Seven-page analytical report (Q1–Q12 + SQL)
│   └── Zippto-answers.md      # Generated answer table & shared SQL
├── docs/
│   ├── METHODOLOGY.md
│   ├── DATA_DICTIONARY.md
│   └── VALIDATION_REPORT.md
├── data/README.md             # Local source.zip instructions (raw archive git-ignored)
├── check.py                   # Dashboard filter regression checks
├── check_pages.py             # All 7 Streamlit pages render smoke test
├── check_chat.py              # Chatbot routing, formatting & multi-turn tests
├── check_analytics.py         # 15 independent analytical regression checks
├── AI_USAGE_LOG.md            # Genuine AI usage & verification log
├── questions.md               # Official 12 business questions
├── requirements.txt           # Pinned Python dependencies
├── start.bat                  # Windows one-click setup & launch script
├── .streamlit/config.toml     # Dark theme & custom sidebar config
└── .devcontainer/devcontainer.json
```

---

## Local Installation & Running

Requires **Python 3.12** (no API keys needed). Windows users can also double-click `start.bat`.

```sh
python -m venv .venv
# Windows: .venv\Scripts\activate  |  macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

If `data/source.zip` is present locally, it is read directly. Otherwise, `dataset.py` downloads the official v1.1 archive once, checks its SHA-256 digest (`51695f15...2946e`), and caches it in temporary storage.

---

## Automated Testing

Run from the repository root (see [docs/VALIDATION_REPORT.md](docs/VALIDATION_REPORT.md) for full details and recorded results):

```sh
python analysis.py          # Optional: regenerates sql/*.sql and reports/Zippto-answers.md
python check.py             # Overview KPIs & filters
python check_pages.py       # All 7 Streamlit pages render cleanly
python check_chat.py        # Read-only guard, Q1–Q12, intents, follow-ups & chart regressions
python check_analytics.py   # 15 independent data, boundary, cost, experiment & forecast checks
```

---

## Deployment

Deployed on **Streamlit Community Cloud** at [zippto-night-owl-web.streamlit.app](https://zippto-night-owl-web.streamlit.app/):

1. Connect `https://github.com/pooja1932/zippto-night-owl` with entrypoint `app.py`.
2. Streamlit installs pinned dependencies from `requirements.txt`.
3. Because raw data is git-ignored, cold starts automatically fetch and SHA-256-verify the official v1.1 archive via `dataset.py`.
4. `.streamlit/config.toml` applies the dark palette and custom sidebar navigation.

---

## Known Limitations & Assumptions

- **Single dataset snapshot:** Reflects Zippto v1.1 (16 weeks total, 8 post-launch weeks); automated checks verify internal consistency, not a private answer key.
- **Short forecast window:** Only eight launch weeks and one full four-week validation window exist, so rolling MAE may be optimistic and excludes holidays, promotions, or stockouts.
- **Experiment scope:** Randomization tests the *free-delivery waiver* only—it cannot measure the causal profitability of opening stores overnight.
- **Self-selected cohorts:** Daytime buyer comparisons are descriptive and cannot establish causal displacement or habit formation.
- **Fixed cost avoidability:** All 896 enabled store-nights had deliveries in v1.1; confirm which nightly store costs are truly avoidable before closing stores.
- **Local chatbot scope:** Uses text similarity and fixed SQL templates rather than an LLM; inspect the displayed scope and SQL before relying on any response.
