# Zippto Night Owl — Analytical Methodology

This document explains the architecture, data-cleaning rules, metric definitions, statistical methods, forecasting approach, local chatbot design, and test suite for the Zippto Night Owl project.

---

## 1. Project Architecture

The repository separates data loading, core SQLite modeling, specialized statistical modules, presentation helpers, and Streamlit pages:

| File / Folder | Responsibility |
|---|---|
| `dataset.py` | Locates the official v1.1 archive at `data/source.zip`, or downloads and SHA-256-verifies it once into temporary storage. |
| `analysis.py` | Loads raw tables into an in-memory SQLite database, builds the cleaned pipeline (`events`, `clean`, `launch`, `fixed`, `margins`), and defines Q1–Q12. |
| `audit_metrics.py` | Builds the step-by-step data-quality audit table and city-by-band unit-economics totals. |
| `experiment.py` | Runs the randomized free-delivery A/B experiment analysis across all 42,000 assigned customers. |
| `growth.py` | Analyzes daytime spillover cohorts and runs expanding-window rolling validation for the four-week night demand forecast. |
| `ask_data.py` | Local intent router combining TF-IDF cosine similarity, fixed read-only SQL templates (`PRAGMA query_only=ON`), and shared Python modules. |
| `design.py` | Shared Streamlit theme, Indian rupee/percentage formatters, sidebar navigation, PDF download buttons, and Plotly chart builders. |
| `app.py` | Overview page with interactive filters and the fixed-period Q1–Q12 SQL tab. |
| `pages/*.py` | Six focused pages: Experiment, Data Quality, Unit Economics, Daytime Behaviour, Night Forecast, and Ask the Data. |
| `sql/` | Generated setup SQL (`00_setup.sql`) and individual query files (`q01.sql`–`q12.sql`). |
| `reports/` | Generated answer table (`Zippto-answers.md`), CFO memo (`CFO-memo.pdf`), and full analytical report (`Night-Owl-report.pdf`). |
| `check*.py` | Automated regression checks for dashboard filters, all pages, chatbot routing, and analytical invariants. |

---

## 2. Dataset Relationships

The v1.1 archive covers 16 weeks (**3 August – 22 November 2026**) with night delivery launching on **28 September 2026 at 00:00 IST** (week 9):

- `orders.csv` (`raw`): One row per raw order/refund event. Linked to stores by `store_id` and to customers by `customer_id`. Refund rows carry negative `gmv`, `status='REFUNDED'`, and an `order_id` ending in `-R`.
- `stores.csv` (`stores`): Master lookup table keyed by `store_id`. Supplies the canonical `city` spelling and the `night_enabled` flag (`'True'` / `'False'`).
- `experiment_assignment.csv` (`assignment`): Randomized customer-level table keyed by `customer_id` assigning 42,000 users to `control` or `free_delivery`.
- `cost_rider_by_hour.csv` (`rates`): Lookup table mapping IST `hour` (`0`–`23`) to `rider_cost_per_order` (INR).
- `cost_sheet.json` (`costs`): Scalar cost parameters:
  - `gross_margin_on_goods` (`0.22`)
  - `packaging_cost_per_order` (`₹7`)
  - `night_store_cost_per_store_per_night_inr` (`₹2,300`)

---

## 3. Data Cleaning Methodology

Cleaning runs sequentially inside SQLite (`analysis.py`) so every downstream page and query reads the exact same definitions:

1. **Canonicalize city names**: Join `raw` to `stores` on `store_id` and replace raw city aliases (e.g., `BLR`, `Bangalore`) with the canonical store-master city (`Bengaluru`).
2. **Convert UTC timestamps to IST**: Any `created_at` ending in `Z` is shifted forward by **+5 hours 30 minutes** (`+330 minutes`). Timestamps without `Z` are already IST. Converting *before* classification ensures orders crossing midnight or 04:00 IST land in the correct hour band and launch period.
3. **Deduplicate after normalization**: `SELECT DISTINCT` collapses repeated rows that only differed by city spelling or timezone encoding, verified by a unique index on `events(order_id)`.
4. **Exclude test orders**: Filter `is_test = 'False'`.
5. **Exclude cancellations**: Keep only `status = 'DELIVERED'` rows in `clean`.
6. **Link refunds to original orders**: Aggregate non-test `REFUNDED` rows ending in `-R` by stripping the `-R` suffix, flip the negative `gmv` sign to positive refunded value, and `LEFT JOIN` onto `clean`. Refunds reduce Net GMV and appear in the refund rate without inflating delivered order counts.

In the v1.1 archive, these steps trace **340,249 raw rows** down to **316,981 delivered orders** across all 16 weeks (**173,726 post-launch**: 29,343 night and 144,383 day).

---

## 4. Business Metric Definitions

- **Night**: Orders placed from **00:00:00 to 03:59:59 IST** (`hr < 4`). Midnight (`00:00`) is **Night**.
- **Day**: Orders placed from **04:00:00 to 23:59:59 IST** (`hr >= 4`). Exactly `04:00:00` is **Day**.
- **Since launch**: Delivered orders with `ist >= '2026-09-28'`.
- **Net GMV (Q2)**: `sum(gmv - refund)` over post-launch delivered orders.
- **Night share (Q3)**: Percentage of post-launch delivered orders with `hr < 4`.
- **AOV (Q4)**: Mean gross order value `avg(gmv)` before refunds.
- **On-time % (Q5)**: Share of delivered orders where `delivered_minutes <= promised_minutes`.
- **Night repeat % (Q8)**: Among customers with at least one night order since launch, the share placing 2 or more night orders.
- **Refund rate (Q9)**: `100 * sum(refund) / sum(gmv)` by hour band.
- **Precision rule**: All ratios, margins, differences, and lifts are calculated at full floating-point precision and rounded only for final display. This prevents double-rounding errors (for example, Q12 lift is `14.8549978%`, which displays as `14.8550%` at 4 dp and `14.85%` at 2 dp—not `14.86%`).

---

## 5. Contribution Margin Formula

Variable contribution before fixed store costs is computed per post-launch delivered order from the cost sheet and hourly rider table:

$$\text{Before store costs} = 0.22 \times (\text{GMV} - \text{discount}) + \text{delivery\_fee} - \text{rider\_cost\_by\_hour} - \text{packaging}$$

Fixed nightly dark-store costs are calculated separately in the `fixed` SQL view:

$$\text{City fixed charge} = (\text{night-enabled stores in city}) \times (\text{scheduled launch nights}) \times \text{night\_store\_cost}$$

Every night-enabled store is charged for **every scheduled night**—even if a store records zero deliveries on that night—so fixed costs cannot silently disappear on quiet nights. Aggregating fixed charges at the city level prevents multiplying the cost by the number of orders.

For Day orders, fixed night store cost is `0`. For Night orders:

$$\text{Contribution margin} = \sum \text{Before store costs} - \text{City fixed charge}$$

---

## 6. Experiment Methodology

The free-delivery experiment compares `control` (20,902 users) and `free_delivery` (21,098 users) at the **randomized customer level**:

- **Intent-to-treat denominator**: All 42,000 assigned users remain in the analysis via `LEFT JOIN` from `assignment`, including users who placed zero night orders. Dropping non-ordering users would break randomization and inflate order frequency and conversion.
- **Sample-ratio mismatch (SRM) check**: A two-sided normal approximation tests whether the split deviates from 50/50 (`p = 0.339`). Pre-launch order balance is checked identically (`p = 0.826`).
- **Confidence intervals and p-values**: Two-sided normal tests and 95% confidence intervals (`diff ± 1.96 × SE`) quantify sampling uncertainty around point estimates.
- **Cluster-aware AOV variance**: Because one customer can place multiple orders, AOV uses delta-method user-level residuals rather than naive order-level variance.
- **Before-store vs. allocated margin**: Pre-store contribution isolates the incremental pricing effect of waiving delivery fees when stores are already open. Allocated margin divides shared store-night fixed costs across deliveries, linking customers together.
- **Scope limitation**: The experiment tests the *fee waiver* only—it cannot measure the causal profit of opening stores overnight.
- **Novelty trend**: A within-user change metric (`weeks 5–8 mean − weeks 1–4 mean`) checks whether the lift decayed over time.
- **Daytime spillover (Bonus Feature 1)**: Compares pre- and post-launch daytime orders both across self-selected cohorts (descriptive only; cannot prove causality) and across the randomized waiver arms (causal test of the waiver on daytime demand).

---

## 7. Forecasting Methodology (Bonus Feature 2)

`growth.py` forecasts aggregate weekly night orders across all four cities for the four weeks immediately following the dataset (**23 November – 20 December 2026**):

- **Candidate baselines**:
  1. `Last week`: repeats the most recent observed week.
  2. `Recent four`: mean of the last four observed weeks.
  3. `All available`: mean of all observed weeks so far.
- **Expanding-window rolling validation**: At cutoffs `end = 4, 5, 6, 7`, each model fits *strictly* on `y[:end]` and predicts the available future weeks `y[end:end+4]`. No model ever sees future observations.
- **Model selection**: Horizons H1–H4 are weighted equally in `Mean MAE`. The lowest-MAE model (`Last week`, MAE `37.21`) is refit on all 8 observed weeks to produce the four-week plan (`3,538/week`, `14,152` total).

---

## 8. Chatbot Architecture — Ask the Data (Bonus Feature 3)

The **Ask the Data** assistant runs entirely locally without any LLM or external API:

1. **Input guardrails**: Rejects empty prompts, SQL-like injection patterns, and cities outside the four launch markets.
2. **Explicit Q1–Q12 lookup**: Matches `Q1`–`Q12` directly to the official SQL files in `sql/`.
3. **Domain intent routing**: Detects recommendations, forecasts, loss drivers, free-delivery experiment questions, and data-quality questions, delegating straight to `audit_metrics.py`, `experiment.py`, and `growth.py`.
4. **Local TF-IDF classifier**: For general metric questions, computes cosine similarity against curated phrase examples with a `0.24` rejection threshold.
5. **Conversational follow-ups**: Carries forward missing metric, city, or band context from the previous turn (e.g., *“What about Mumbai?”*, *“And during the day?”*).
6. **Defense-in-depth read-only execution**: Only developer-approved aggregate `SELECT` templates execute against a cached SQLite copy locked with `PRAGMA query_only=ON`.

---

## 9. Assumptions and Limitations

- **Single dataset version**: Results reflect the official Zippto v1.1 archive (16 weeks total, 8 post-launch weeks).
- **Short forecast history**: Only eight launch weeks and one full four-week validation window exist, so rolling MAE may be optimistic and cannot capture holidays, seasonality, or supply constraints.
- **Unmet demand is unobserved**: Orders measure fulfilled demand, not stockouts or app sessions without delivery availability.
- **Refund treatment**: Refunds reduce Net GMV (Q2) and are reported in refund rate (Q9). Goods margin in the cost sheet uses `0.22 × (GMV − discount)` plus delivery fee.
- **Avoidable fixed costs**: All 896 enabled store-nights recorded at least one delivery in v1.1. Before closing overnight stores, confirm which store costs are truly avoidable.
- **Fee waiver ≠ store opening**: Randomization isolates free delivery vs. standard fees, not night availability vs. closed stores.
- **Local chatbot scope**: Unsupported phrasing can fall below the similarity threshold or select a different template; users should inspect the displayed scope and SQL.

---

## 10. Running Validation Tests

From the repository root in your Python environment, run:

```sh
python check.py
python check_chat.py
python check_pages.py
python check_analytics.py
```

| Script | What it verifies |
|---|---|
| `check.py` | Overview page KPIs, night/city/week/group filters, and store-level breakdown. |
| `check_chat.py` | Read-only SQLite guard, INR formatter, Q1–Q12 answers, natural-language intents, forecast chart ordering, unrounded lift display, injection rejection, and multi-turn Streamlit chat follow-ups. |
| `check_pages.py` | Renders all 7 Streamlit pages end-to-end with zero exceptions. |
| `check_analytics.py` | 15 independent analytical regression checks covering deduplication, refund linkage, IST/UTC midnight & 04:00 boundaries, launch-date cutoff, fixed costs including a synthetic zero-order store-night, non-overlapping experiment arms, zero-order inclusion, double-rounding protection, chronological forecast ordering, rolling-validation leakage perturbation, and independent contribution-margin reconciliation. |
