# AI Usage & Verification Log — Zippto Night Owl

This log records how AI tools genuinely assisted development across the project lifecycle, what concrete defects were caught during verification, and the remaining limits of automated testing.

---

## 1. AI-Assisted Development Scope

AI assistance (ChatGPT during initial build and report drafting; Antigravity for subsequent verification, code documentation, analytical regression testing, and final submission documentation) supported:

- Writing the initial in-memory SQLite cleaning pipeline and Q1–Q12 queries (`analysis.py`, commit `e070549`, 21 Dec 2026).
- Building the multi-page Streamlit modules (`experiment.py`, `audit_metrics.py`, `growth.py`, `ask_data.py`, `design.py`, `pages/*.py`, 22 Dec 2026).
- Drafting the CFO memo and analytical report (`reports/CFO-memo.pdf`, `reports/Night-Owl-report.pdf`), with the full 7-page report manually replaced and verified read-only (commit `9d0d2b4`, 23 Dec 2026).
- Adding docstrings, beginner-friendly comments, `docs/METHODOLOGY.md`, and the 15-check regression script `check_analytics.py` (commit `b5ba402`, 24 Dec 2026).
- Final documentation (`README.md`, `docs/DATA_DICTIONARY.md`, `docs/VALIDATION_REPORT.md`) and submission audit (25 Dec 2026).

All automated checks ran against the supplied Zippto v1.1 archive. Automated tests verify internal consistency and logic invariants; they do not compare against any private answer key.

---

## 2. Genuine Issues Caught & Corrected

### 2.1 Q12 Double-Rounding Error (`14.86%` → `14.85%`)
- **What went wrong:** An early summary reported a **14.86%** night-order lift by rounding the 4-decimal SQL output (`14.8550%`) a second time.
- **How it was detected:** Checking full precision from the raw integer counts:
  `100 × ((15,754 / 21,098) / (13,589 / 20,902) − 1) = 14.8549978189%`.
- **Correction:** Added `_unrounded_q12()` in `ask_data.py` and used unrounded group rates in `pages/1_Experiment.py` so the 2-dp display correctly renders **14.85%** (while 4-dp SQL tables still show `14.8550%`). Guarded by explicit assertions in `check_chat.py` and Check 12 of `check_analytics.py`.

### 2.2 Chat Test Entrypoint Failure After Navigation Redesign
- **What went wrong:** The first automated chat test opened `pages/6_Ask_the_Data.py` directly without starting from the app entrypoint, failing when Streamlit could not resolve page navigation links after the sidebar redesign.
- **How it was detected:** Running `check_chat.py` in Streamlit `AppTest` mode.
- **Correction:** Updated `check_chat.py` to launch `app.py` first, switch to `pages/6_Ask_the_Data.py`, and execute the three-turn Hyderabad night → Mumbai night → Mumbai day follow-up sequence (commit `58bc07d`).

### 2.3 Forecast Chart Chronological Ordering
- **What went wrong:** The original `pages/5_Night_Forecast.py` (commit `f7537f3`) formatted dates to strings (`%Y-%m-%d`) and passed a pivoted table directly into `st.bar_chart`, without explicitly enforcing chronological categorical order on formatted labels.
- **How it was detected:** Review of forecast plotting during the dashboard finalization pass (commit `58bc07d`), ensuring human-readable `%d %b` labels (`28 Sep`, `05 Oct`, …, `14 Dec`) never sort alphabetically (`05 Oct` before `28 Sep`).
- **Correction:** Implemented `design.build_forecast_figure()`, which sorts by real `datetime` index *before* formatting labels and locks `xaxis.categoryorder='array'` with `categoryarray`. Verified by `check_chat.py` and Check 13 of `check_analytics.py`.

### 2.4 Duplicate Chatbot Chart Element ID
- **What went wrong:** Asking for the same chart twice within a single Streamlit chat session (e.g., typing *“night forecast”* twice) could trigger a `StreamlitDuplicateElementId` exception when Plotly elements lacked distinct per-message keys.
- **How it was detected:** Multi-turn interactive testing on `pages/6_Ask_the_Data.py` (commit `58bc07d`).
- **Correction:** Assigned a unique per-turn key (`chart_key = f'chat_chart_{idx}'`) in `pages/6_Ask_the_Data.py` and forwarded it to `design.bars()` and `st.plotly_chart()`. Guarded by a dedicated regression check in `check_chat.py` that asks *“night forecast”* twice sequentially.

---

## 3. Analytical Verification & Independent Regression Testing

To go beyond repeating SQL formulas inside tests, `check_analytics.py` (added 24 Dec 2026) independently parses the raw `data/source.zip` CSV/JSON files using Python's standard library and tests synthetic SQLite boundary cases against the production `setup` SQL:

- **Deduplication & normalization:** Raw `order_id` deduplication removes **3,702** repeated rows (exact whole-row matching catches only **1,133**). Normalization of city spellings and UTC timestamps runs *before* deduplication.
- **Timezone & launch boundaries:** Isolated synthetic tests confirm midnight IST/UTC maps to `Night`, `04:00` IST/UTC maps to `Day`, and `2026-09-27 23:59:59` IST (or `18:29:59Z`) is excluded from `launch`.
- **Fixed store costs:** Verified `16 × 56 × ₹2,300 = ₹20,60,800`. Even though all 896 enabled store-nights had deliveries in v1.1, a synthetic zero-order store-night test proves empty enabled nights are still charged (`2 × 2 × ₹2,300 = ₹9,200`).
- **Experiment integrity:** Verified all **42,000** assigned users remain in the denominator with zero overlap between arms; randomization isolates the fee waiver only, not night store opening.
- **Forecast leakage check:** Perturbing week index `6` (`+10,000` orders) leaves all rolling-validation predictions at cutoffs `end <= 6` unchanged.
- **Contribution margin reconciliation:** Independent stdlib aggregation matches both `audit_metrics.metrics()` and SQLite `margins` within `₹0.01`.

---

## 4. Known Limits

- The local chatbot (`ask_data.py`) uses TF-IDF cosine similarity (`0.24` threshold) and fixed SQL templates rather than a generative LLM. Unusual phrasing can miss or match a nearby template, so users should inspect the displayed scope and SQL.
- A high repeat rate (`85.72%`) cannot establish long-term habit formation or causal retention from eight weeks of launch history.
- Verified PDF reports were checked read-only for page counts, SQL accuracy, and numerical consistency; they are not auto-regenerated by `analysis.py`.
