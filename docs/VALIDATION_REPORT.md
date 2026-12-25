# Validation Report — Zippto Night Owl

**Run date:** 25 December 2026  
**Environment:** Windows · Python `.venv` · Zippto Night Owl v1.1 (`data/source.zip`)  
**Command runner:** `.venv\Scripts\python.exe <script>` from repository root

All four automated test suites passed with exit code `0`. Standard Streamlit bare-mode warnings (`missing ScriptRunContext` / `MemoryCacheStorageManager`) appeared on stdout/stderr during CLI test runs and did not affect any assertion.

---

## 1. Test Suite Summary

| Script | Purpose | Exit Code | Duration | Actual Output |
|---|---|---|---|---|
| `check.py` | Verifies Overview page KPIs, `Night` / `Hyderabad` / `2026-09-28` / `control` filters, and `Store` breakdown using Streamlit `AppTest`. | `0` | `56s` *(standalone)* | `Dashboard checks passed.` |
| `check_pages.py` | Launches `app.py`, switches through all 6 sub-pages (`1_Experiment.py`–`6_Ask_the_Data.py`), toggles the `Day` waterfall on Unit Economics, and asserts zero exceptions. | `0` | `4m51s` *(concurrent run)* | `All 7 pages passed.` |
| `check_chat.py` | Validates `PRAGMA query_only=ON`, Indian rupee formatting (`inr()`), official `Q1`–`Q12` outputs, natural-language intents, forecast chronology (`build_forecast_figure`), double-rounding protection (`+14.85%`, never `14.86%`), SQL-injection / unknown-city rejection, multi-turn follow-ups (`−₹52.14` → `−₹9.41` → `₹97.14`), and repeated chart rendering without duplicate element IDs. | `0` | `5m49s` *(concurrent run)* | `Chat checks passed.` |
| `check_analytics.py` | Executes 15 independent regression checks over the raw v1.1 archive (Python stdlib `csv`/`json`/`zipfile`/`decimal`) and isolated synthetic SQLite boundary databases executing the production `setup` SQL. | `0` | `5m24s` *(concurrent run)* | `All 15 analytical regression checks passed.` |

> **Note on `check.py` timing:** When initially started concurrently alongside four other heavy in-memory SQLite processes, `check.py`'s `AppTest(..., default_timeout=90)` exceeded 90 seconds due to shared CPU contention. Re-running `check.py` standalone completed in `56s` with exit code `0`.

---

## 2. Detailed Script Coverage

### 2.1 `check.py` — Overview Dashboard Checks
- Asserts initial `Delivered orders = 173,726`.
- Filters `Hour band = Night` and asserts `29,343` orders, `−₹21.52` margin/order, `85.72%` repeat customers, and `₹475.08` AOV.
- Filters `City = Hyderabad` and asserts `−₹52.14` margin/order.
- Applies `Week starting = 2026-09-28`, `Experiment group = control`, and `Group by = Store`, asserting zero exceptions and non-empty results.

### 2.2 `check_pages.py` — All 7 Pages Smoke Test
Actual titles verified:
- `app.py` → `Night delivery performance`
- `pages/1_Experiment.py` → `Did free delivery pay off?`
- `pages/2_Data_Quality.py` → `From raw rows to delivered orders`
- `pages/3_Unit_Economics.py` → `Are nights paying for themselves?` *(including switching radio to `Day`)*
- `pages/4_Daytime_Behaviour.py` → `Do night buyers order more during the day?`
- `pages/5_Night_Forecast.py` → `Four weeks of night demand`
- `pages/6_Ask_the_Data.py` → `Ask the data`

### 2.3 `check_chat.py` — Local Assistant & UI Regression Checks
- Database lock: confirms `PRAGMA query_only` returns `(1,)`.
- Formatting: `inr()` checks for Indian lakh/crore grouping and typographic minus (`₹6,31,513`, `−₹21.52`, `₹3,21,23,771.74`, `₹0.00`).
- Official `Q1`–`Q12` lookups match expected answers verbatim.
- Natural-language prompts (orders, repeat, margin, share, AOV, net GMV, refund, on-time, duplicates, total loss, profitability, loss drivers, city compare, recommendation, and 8 forecast phrasings returning `14,152` orders).
- Chronological forecast chart: asserts `xaxis.categoryorder == 'array'` and exact 12-week sequence starting `28 Sep`.
- Experiment precision: verifies `+14.85%` in summaries/KPIs (never `14.86%`) and `14.8550%` in 4-dp display rows.
- Safety & ambiguity: rejects `'weather'`, `'select * from raw'`, `'drop table launch'`, `'tell me a joke'`, `'delhi orders'`; asks clarification for `'Hyderabad'`.
- Multi-turn `AppTest` flow starting from `app.py` → `pages/6_Ask_the_Data.py`: asserts `['−₹52.14', '−₹9.41', '₹97.14']`, forecast total `14,152`, and asks `'night forecast'` **twice** to confirm no `StreamlitDuplicateElementId` error.

### 2.4 `check_analytics.py` — 15 Independent Analytical Regression Checks

| # | Check | Status | What Is Verified |
|---|---|---|---|
| 01 | No duplicate cleaned order IDs | **PASS** | `events` and `clean` have unique `order_id`s matching distinct raw IDs. |
| 02 | No test or cancelled orders in cleaned data | **PASS** | Zero rows in `clean` have `is_test != 'False'` or `status != 'DELIVERED'`. |
| 03 | All eligible refunds are correctly linked | **PASS** | Independent stdlib parse of `-R` refund rows matches `clean.refund` IDs and amounts exactly (`10,005` matched); no `-R` ID leaked into delivered orders. |
| 04 | Day and night orders sum to total post-launch orders | **PASS** | `Day + Night == 173,726 == launch == clean (ist >= '2026-09-28')`. |
| 05 | Midnight (IST & UTC) is classified as Night | **PASS** | Synthetic DB running production `setup` classifies `2026-09-28 00:00:00`, `2026-09-27T18:30:00Z`, and `2026-09-28 03:59:59` as `Night`. |
| 06 | 04:00 AM (IST & UTC) is classified as Day | **PASS** | Synthetic DB classifies `2026-09-28 04:00:00` and `2026-09-27T22:30:00Z` as `Day`. |
| 07 | Launch date boundary is handled correctly | **PASS** | Synthetic `2026-09-27 23:59:59` and `2026-09-27T18:29:59Z` are excluded from `launch`; production `min(launch.ist) >= '2026-09-28 00:00:00'`. |
| 08 | Fixed store costs include all enabled store-nights | **PASS** | Independent count of `night_enabled='True'` stores (`16`) × `56` nights × `₹2,300` = `₹20,60,800`, matching `fixed` and `audit_metrics.metrics()` per city and total. |
| 09 | Synthetic zero-order store-nights are charged correctly | **PASS** | Synthetic city with 2 enabled stores (1 with a single order on night 1 only, 1 with zero orders) and 1 disabled store across 2 nights charges `2 × 2 × ₹2,300 = ₹9,200` and deducts the full amount from `margins.cm`. |
| 10 | Experiment groups are unique and non-overlapping | **PASS** | Zero duplicate `customer_id`s, disjoint `control` / `free_delivery` sets, 100% coverage of `launch` customers. |
| 11 | Zero-order assigned customers remain included | **PASS** | `control_n + free_n == 42,000`; both arms contain non-ordering users and `orders / assigned_n` matches `experiment.calculate()`. |
| 12 | Experiment lift avoids double rounding | **PASS** | Full-precision `Decimal` lift (`14.8549978189%`) agrees with `_unrounded_q12()` and `experiment.calculate()`, renders `14.85%` at 2 dp (not `14.86%`), and matches SQL 4-dp `14.855`. |
| 13 | Forecast dates and chart order are strictly chronological | **PASS** | Weekly history and 4-week forecast have strictly increasing 7-day spacing; `build_forecast_figure` `categoryarray` matches exact chronological order. |
| 14 | Forecast rolling validation uses no future observations | **PASS** | Every backtest prediction equals `candidates(y.iloc[:end])`, and adding `+10,000` to week index `6` leaves all predictions at cutoffs `end <= 6` identical. |
| 15 | Contribution margin reconciles with revenue and costs | **PASS** | Independent stdlib calculation from raw `orders.csv`, `stores.csv`, `cost_rider_by_hour.csv`, and `cost_sheet.json` matches `audit_metrics.metrics()` and SQLite `margins` within `₹0.01` for every city and band. |

---

## 3. Additional Submission Audit Checks (25 Dec 2026)

| Audit Item | Result | Evidence |
|---|---|---|
| All 12 SQL queries match expected results | **PASS** | Re-executed `analysis.py` `questions[0..11]`; exact match with `reports/Zippto-answers.md` and `sql/q01.sql`–`q12.sql`. |
| 7-page analytical report PDF | **PASS** | `reports/Night-Owl-report.pdf` = `7` pages (`142,446` bytes); read-only verified previously with all 12 answers & SQL queries. |
| 1-page CFO memo PDF | **PASS** | `reports/CFO-memo.pdf` = `1` page (`45,365` bytes); matches page 1 of the full report. |
| No credentials or raw datasets tracked by Git | **PASS** | `git ls-files` contains zero `.zip`, `.csv`, `.env`, or `secrets.toml` files. |
| Dataset loader fallback & SHA-256 verification | **PASS (cached path)** | Calling `dataset.source(empty_tmp_dir)` returned the cached temp archive (`9,098,609` bytes) matching digest `51695f15...2946e`. *(Fresh network download was not forced inside the offline sandbox.)* |
| Git commit history across development days | **PASS** | Genuine commits spanning `2026-12-21` (2), `2026-12-22` (6), `2026-12-23` (1), and `2026-12-24` (1), plus today's uncommitted documentation updates. |

---

## 4. Official Competition Requirements Verification

### Mandatory Requirements (100 marks)

| ID | Requirement | Marks | Status | Verified Implementation Evidence |
|---|---|---|---|---|
| **M1** | Data Quality | 12 | **PASS** | `pages/2_Data_Quality.py`, `audit_metrics.py`, `analysis.py`; verified by `check_analytics.py` Checks `01`–`07`. |
| **M2** | Unit Economics | 18 | **PASS** | `pages/3_Unit_Economics.py`, `audit_metrics.py`; all `896` enabled store-nights charged (`₹20,60,800`), verified by Checks `08`–`09` and `15`. |
| **M3** | All 12 Business Questions with SQL | 20 | **PASS** | `sql/00_setup.sql`, `sql/q01.sql`–`q12.sql`, `reports/Zippto-answers.md`, `reports/Night-Owl-report.pdf` (pages 5–7), Overview SQL tab. |
| **M4** | Experiment Analysis | 20 | **PASS** | `pages/1_Experiment.py`, `experiment.py` (42,000 assigned users, SRM, 95% CIs, delta-method AOV, weekly trend); verified by Checks `10`–`12`. |
| **M5** | Interactive Dashboard | 12 | **PASS** | `app.py` (Overview) — **KPIs:** delivered orders, GMV, AOV, margin per order, repeat rate, and on-time %; **Filters:** city, hour band, week, and experiment group; **Interactive drill-down:** City / Store / Hour radio breakdown with CSV download; verified by `check.py` and `check_pages.py`. |
| **M6** | One-page CFO Memo | 10 | **PASS** | `reports/CFO-memo.pdf` (1 page, `45,365` bytes) & Page 1 of `reports/Night-Owl-report.pdf` — contains the **business decision** (pause expansion & keep delivery fees), **three pieces of evidence** (`01` ₹6.32 lakh overnight loss; `02` city-level loss concentration; `03` free-delivery +14.85% orders vs. −₹12.48 pre-store contribution/user), and **risks & decision rule**. |
| **M7** | AI Judgment | 8 | **PASS** | `AI_USAGE_LOG.md` documenting genuine AI-assisted work, detected defects, corrections, and verification limits, backed by `check_analytics.py`. |

### Bonus Features (+30 marks collectively)

| Bonus | Feature | Status | Verified Implementation Evidence |
|---|---|---|---|
| **Bonus 1** | Daytime ordering behaviour of night customers | **PASS** | `pages/4_Daytime_Behaviour.py`, `growth.py` — pre- vs. post-launch cohort comparison and randomized waiver CI; rendered cleanly by `check_pages.py`. |
| **Bonus 2** | Four-week night demand forecasting | **PASS** | `pages/5_Night_Forecast.py`, `growth.py` — rolling-validation baseline selection (`Last week`, MAE `37.21`, `14,152` 4-week total); verified by Checks `13`–`14` and `check_chat.py`. *(Bonus feature only.)* |
| **Bonus 3** | Ask-the-data conversational chatbot | **PASS** | `pages/6_Ask_the_Data.py`, `ask_data.py` — local TF-IDF router, read-only SQLite templates (`PRAGMA query_only=ON`), multi-turn context; verified by `check_chat.py`. |
