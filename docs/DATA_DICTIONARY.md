# Data Dictionary — Zippto Night Owl (v1.1)

This document catalogs every file, column, observed data type, missing-value count, key relationship, and derived analytical column in the official **Zippto Night Owl v1.1** archive (`data/source.zip`, git-ignored). All counts and ranges were profiled directly from the raw archive.

> **Note on definitions:** Official definitions from the archive `README.md`, `questions.md`, and `cost_sheet.json` are stated directly. Where the source documentation does not explicitly define a column, its business meaning is labeled **(Inferred)**.

---

## 1. Archive Files Overview

| File in `source.zip` | Size (bytes) | Rows | Loaded in `analysis.py` as | Primary Key |
|---|---|---|---|---|
| `orders.csv` | 36,922,116 | 340,249 | `raw` | `order_id` *(after deduplication; 336,547 unique raw IDs)* |
| `stores.csv` | 628 | 28 | `stores` | `store_id` |
| `customers.csv` | 1,172,579 | 42,000 | *(not loaded)* | `customer_id` |
| `riders.csv` | 4,094 | 240 | *(not loaded)* | `rider_id` |
| `experiment_assignment.csv` | 1,260,629 | 42,000 | `assignment` | `customer_id` |
| `cost_rider_by_hour.csv` | 208 | 24 | `rates` | `hour` |
| `cost_sheet.json` | 324 | 1 object | `costs` | *(singleton config)* |
| `README.md` | 810 | — | — | Archive release notes (v1.1) |
| `questions.md` | 1,811 | — | — | Official 12 business questions |

`customers.csv` and `riders.csv` are included in the archive as dimension tables but are not needed by the SQLite pipeline because `stores.csv` provides canonical city spelling and `cost_rider_by_hour.csv` provides hourly rider payouts.

---

## 2. Raw Table Schemas

### 2.1 `orders.csv` (`raw` — 340,249 rows)

| Column | Type | Blanks / Nulls | Unique Values | Observed Values / Range | Business Meaning & Notes |
|---|---|---|---|---|---|
| `order_id` | string | 0 | 336,547 | e.g., `O0070731`, refund rows end in `-R` | Order event identifier. 3,702 duplicate rows exist across all statuses (`Q10`). |
| `customer_id` | string (FK) | 0 | 40,403 | e.g., `C035633` | Customer placing the order; links to `customers.customer_id` and `assignment.customer_id`. (1,597 assigned customers placed 0 raw orders.) |
| `store_id` | string (FK) | 0 | 28 | e.g., `SGUR06`, `SMUM04`, `SBEN04` | Fulfilling dark store; links to `stores.store_id`. |
| `rider_id` | string (FK) | 0 | 240 | e.g., `RGUR039`, `RMUM037` | Assigned delivery rider; links to `riders.rider_id`. **(Inferred)** |
| `city` | string | 0 | 13 | `Bengaluru`, `Bangalore`, `BLR`, `bengaluru `, `Mumbai`, `mumbai`, `Bombay`, `Gurugram`, `gurugram`, `Gurgaon`, `Hyderabad`, `hyderabad `, `Hyd` | Uncleaned city label containing case, trailing-space, and alias variants. Replaced by `stores.city` during cleaning (`102,359` rows updated). |
| `created_at` | string (timestamp) | 0 | 333,070 | UTC: `2026-08-24T13:17:47Z` (`102,224` rows)<br>IST: `2026-11-10 18:02:19` (`238,025` rows) | Event timestamp. Naive strings are IST; `Z`-suffixed strings are UTC. After IST conversion: `2026-08-03 06:00:31` to `2026-11-23 05:03:47` (36 `REFUNDED` events fall on `2026-11-23`; latest `clean` delivered order is `2026-11-22 23:59:33`). |
| `source_system` | string | 0 | 2 | `app`: `238,025` · `legacy_pos`: `102,224` | Originating system. Maps **1:1** to timestamp encoding: every `legacy_pos` row uses UTC (`Z`); every `app` row uses IST. |
| `status` | string | 0 | 3 | `DELIVERED`: `321,328` · `REFUNDED`: `10,128` · `CANCELLED`: `8,793` | Order event status. Only `DELIVERED` non-test rows represent completed deliveries. |
| `gmv` | float (INR) | 0 | 105,242 | `−3,166.67` to `4,088.40` | Gross merchandise value before refunds. Negative values appear exclusively on the `10,128` `REFUNDED` rows. |
| `discount` | float (INR) | 0 | 5,120 | `0.00` to `75.00` | Promotional discount deducted from GMV in the cost-sheet revenue formula. **(Inferred)** |
| `delivery_fee` | float (INR) | 0 | 3 | `0.0` (`26,806`), `15.0` (`299,102`), `25.0` (`14,341`) | Delivery fee charged to the customer (`0.0` includes free-delivery orders). |
| `promo_code` | string | 280,899 | 3 | blank (`280,899`), `SAVE15` (`53,726`), `NIGHT15` (`5,624`) | Optional promotional code applied to the order. Blank means no promo code. **(Inferred)** |
| `promised_minutes` | int | 0 | 2 | `10` (`307,854`), `15` (`32,395`) | Promised delivery SLA in minutes. |
| `delivered_minutes` | float | 18,921 | 25 | `4.0` to `27.0` | Actual delivery duration in minutes. Blanks correspond **exactly** to non-delivered rows (`10,128` `REFUNDED` + `8,793` `CANCELLED` = `18,921`). |
| `is_test` | boolean string | 0 | 2 | `'False'` (`339,332`), `'True'` (`917`: `886` delivered, `31` cancelled, `0` refunded) | Flag marking synthetic/internal test rows excluded during cleaning. |

### 2.2 `stores.csv` (`stores` — 28 rows)

| Column | Type | Blanks | Unique Values | Observed Values | Business Meaning & Notes |
|---|---|---|---|---|---|
| `store_id` | string (PK) | 0 | 28 | e.g., `SBEN00`, `SBEN01` | Unique dark-store identifier (7 stores per city). |
| `city` | string | 0 | 4 | `Bengaluru`, `Mumbai`, `Gurugram`, `Hyderabad` (7 each) | Canonical city spelling used to fix `orders.city`. |
| `night_enabled` | boolean string | 0 | 2 | `'True'` (`16`: 4 per city), `'False'` (`12`: 3 per city) | Whether the store operates overnight (`00:00–03:59 IST`) and incurs the nightly fixed store charge. |

### 2.3 `customers.csv` (42,000 rows — not loaded by `analysis.py`)

| Column | Type | Blanks | Unique Values | Observed Values / Range | Business Meaning & Notes |
|---|---|---|---|---|---|
| `customer_id` | string (PK) | 0 | 42,000 | `C000000` – `C041999` *(exact 1:1 ID set with `experiment_assignment.csv`)* | Unique customer identifier. |
| `city` | string | 0 | 4 | `Bengaluru` (`14,374`), `Mumbai` (`12,641`), `Gurugram` (`7,527`), `Hyderabad` (`7,458`) | Customer's canonical home city. **(Inferred)** |
| `signup_date` | date string | 0 | 400 | `2025-06-30` to `2026-08-03` | Date the customer registered. **(Inferred)** |

### 2.4 `riders.csv` (240 rows — not loaded by `analysis.py`)

| Column | Type | Blanks | Unique Values | Observed Values | Business Meaning & Notes |
|---|---|---|---|---|---|
| `rider_id` | string (PK) | 0 | 240 | e.g., `RBEN000` | Unique delivery rider identifier. |
| `city` | string | 0 | 4 | `Bengaluru`, `Mumbai`, `Gurugram`, `Hyderabad` (60 each) | City assigned to the rider. **(Inferred)** |

### 2.5 `experiment_assignment.csv` (`assignment` — 42,000 rows)

| Column | Type | Blanks | Unique Values | Observed Values | Business Meaning & Notes |
|---|---|---|---|---|---|
| `customer_id` | string (PK/FK) | 0 | 42,000 | Matches `customers.customer_id` exactly | Randomized customer assigned to an experiment arm (unique index enforced in SQLite). |
| `experiment_group` | string | 0 | 2 | `control` (`20,902`), `free_delivery` (`21,098`) | Experiment arm for the night free-delivery waiver test. Mutually exclusive; zero overlap. |
| `assigned_at` | date string | 0 | 1 | `2026-09-28` (`42,000`) | Date of assignment (launch day). |

### 2.6 `cost_rider_by_hour.csv` (`rates` — 24 rows)

| Column | Type | Blanks | Unique Values | Observed Values | Business Meaning & Notes |
|---|---|---|---|---|---|
| `hour` | int (PK) | 0 | 24 | `0` – `23` (IST hour) | Hour of day (IST) for matching rider payout rate. |
| `rider_cost_per_order` | float (INR) | 0 | 3 | Hours `0–3`: `58.0` · Hours `4–5, 22–23`: `42.0` · Hours `6–21`: `34.0` | Variable per-order rider payout cost based on order placement hour (IST). |

### 2.7 `cost_sheet.json` (`costs` — 1 singleton object)

| JSON Key | SQLite Column | Value | Meaning |
|---|---|---|---|
| `gross_margin_on_goods` | `goods` | `0.22` | Zippto's gross margin fraction applied to `(GMV − discount)`. |
| `packaging_cost_per_order` | `pack` | `7.0` | Per-order packaging cost (INR). |
| `night_store_cost_per_store_per_night_inr` | `night_cost` | `2300.0` | Fixed nightly dark-store operating cost per night-enabled store per night (INR). |
| `notes` | *(metadata)* | text | Formula note confirming `Net revenue = 22% of (GMV - discount) + delivery fee` and nightly store cost applicability. |

---

## 3. Table Relationships

- `orders.store_id` → `stores.store_id` (many-to-one; supplies canonical `city` and `night_enabled`).
- `orders.customer_id` → `experiment_assignment.customer_id` (many-to-one; 100% of post-launch orders match an assigned customer).
- `orders.customer_id` → `customers.customer_id` (many-to-one; exact same 42,000 IDs as `assignment`).
- `orders.rider_id` → `riders.rider_id` (many-to-one).
- `derived hour (IST)` → `cost_rider_by_hour.hour` (many-to-one; lookup for `rider_cost_per_order`).
- `refund order_id` (ending in `-R`) → `parent delivered order_id` (strip trailing `-R` via `substr(order_id, 1, length(order_id) - 2)`).

---

## 4. Special Conventions & Data-Quality Rules

- **UTC vs. IST timestamps:** `102,224` rows from `legacy_pos` end in `Z` (UTC) and are shifted `+330 minutes` (`+05:30`) to IST in `events`. `238,025` rows from `app` are already naive IST. Shifting flips `17,710` raw rows across the `04:00` IST Day/Night cutoff.
- **Deduplication order:** `SELECT DISTINCT` runs *after* city normalization and timestamp conversion so duplicate rows differing only in spelling or encoding collapse properly (`340,249 → 336,547`, removing `3,702` rows vs. only `1,133` caught by exact raw-row matching).
- **Refund ID convention:** Every `REFUNDED` row (`10,128` raw; `10,005` distinct after deduplication; `0` test rows) carries a `-R` suffix on `order_id` and a negative `gmv`. Stripping `-R` links 100% of distinct refunds to delivered parent orders without inflating order counts.
- **Zero-order experiment users:** `1,597` assigned customers placed no raw orders at all, and many more placed no night orders. `LEFT JOIN` from `assignment` keeps all `42,000` users in every experiment denominator.

---

## 5. Derived Analytical Columns (`analysis.py`)

| Table / View | Column | Definition |
|---|---|---|
| `events` | `ist` | Timestamp converted to IST (`+330 minutes` when ending in `Z`, else unchanged). |
| `events` | `timely` | Boolean (`1`/`0`): `CAST(delivered_minutes AS REAL) <= CAST(promised_minutes AS REAL)`. |
| `clean` | `refund` | Positive refunded GMV linked from `-R` rows (`coalesce(-sum(gmv), 0)`). |
| `clean` | `hr` | Integer IST hour (`0`–`23`) extracted from `ist`. |
| `launch` | `band` | `'Night'` when `hr < 4` (`00:00–03:59 IST`), else `'Day'` (`04:00–23:59 IST`). |
| `launch` | `before_store` | Variable contribution per order: `goods * (gmv - discount) + delivery_fee - rider_cost_per_order - pack`. |
| `fixed` (view) | `charge` | City-level fixed cost: `count(enabled_stores) * 56 nights * night_cost` (includes zero-order nights). |
| `margins` (view) | `n`, `cm` | Order count and contribution margin (`sum(before_store) - charge` for `Night`, `sum(before_store)` for `Day`). |

---

## 6. Financial Metric Definitions

- **GMV:** Sum of `gmv` across delivered orders (before subtracting refunds).
- **Net GMV (Q2):** `sum(gmv - refund)` over post-launch delivered orders.
- **AOV (Q4):** Average gross order value `avg(gmv)` before refunds.
- **Net revenue (cost sheet):** `0.22 × (gmv − discount) + delivery_fee` (goods margin plus delivery fees).
- **Before-store contribution:** Net revenue minus hourly rider cost minus ₹7 packaging.
- **Contribution margin (Q6, Q7):** Before-store contribution minus allocated/city-level fixed night store costs (`₹2,300` per night-enabled store per scheduled night for `Night` orders; `₹0` for `Day`).
- **Refund rate (Q9):** `100 × sum(refund) / sum(gmv)` by hour band.
