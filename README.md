# Blinkit Regional Operations Analytics Capstone — Mumbai & Bengaluru

## Contents (A1 to E5, in Order)

- **Part A — Clean Data & Baseline:** [A1](#a1-data-cleaning--reconciliation-cleanpy) · [A2](#a2-sla-compliance-kpi-card--boundary-check--10-vs--10) · [A3](#a3-baseline-in-sql-qcdb--sqla3_baselinesql-vs-pandas-analysispy) · [A4](#a4-stakeholder-map-interest-vs-influence-grid)  
- **Part B — Segment & Diagnose:** [B1](#b1-by-time-of-day--sql-sqlb1_time_of_daysql) · [B2](#b2-by-dark-store-cluster--sql-cte--dense_rank-sqlb2_cluster_ranksql) · [B3](#b3-by-product-category--pandas-analysispy) · [B4](#b4-top-3-bottleneck-patterns-excess-late-orders-formula) · [B5](#b5-statistical-evidence-check-welch-95-confidence-intervals-ddof1)  
- **Part C — Dashboard Specification:** [C1](#c1-five-worksheets-4-marks) · [C2](#c2-interactivity-specification-3-marks) · [C3](#c3-canvas-layout-1200--768--refresh-strategy-2-marks) *(full text in [dashboard\_spec.md](http://dashboard_spec.md))*  
- **Part D — AI-Assisted Analysis:** [D1](#d1-first-read-prompt--180-words) · [D2](#d2-audit-of-unverified-ai-first-read-8-errors-found--proved) · [D3](#d3-reusable-pipeline-pipelinepy)  
- **Part E — Decision, Explainer, Extension & Quality:** [E1](#e1-decision-memo--400-words-excluding-evidence-table) · [E2](#e2-plain-english-explainer-for-dark-store-managers--200-words) · [E3](#e3-extension--x1-distance-sqlx1_distancesql) · [E4](#e4-ai-use-log--validation-note--150-words-prose--table) · [E5](#e5-engineering--documentation-quality-checklist)

## Part A: Clean Data and the Baseline 

### A1

| Step / Metric | Rows | Checkpoint | Status |
| :---- | ----: | ----: | :---- |
| Raw rows (`orders_raw.csv`) | 20,702 | 20,702 | PASS |
| Exact duplicate rows removed | 240 | 240 | PASS |
| Test records removed (`customer_id = test_01`) | 30 | 30 | PASS |
| **Rows after cleaning (`orders_clean.csv`)** | **20,432** | **20,432** | **PASS** |
| — Cancelled (blank `delivery_minutes`, excluded from SLA denominator) | 660 (3.23%) | 660 | PASS |
| — Delivered (SLA compliance denominator) | 19,772 (96.77%) | 19,772 | PASS |

**Reconciliation checks:** `20,702 − 240 − 30 = 20,432`; `660 + 19,772 = 20,432`. Unique `order_id` duplicates remaining: `0`. Unmatched `store_id`s after merge: `0`. Clean cities: `['Bengaluru', 'Mumbai']`.

**What would go wrong if each step were skipped (one sentence per step):**

1. **Remove exact duplicate rows (240 rows):** Those 240 duplicate orders would be double-counted in order volume, late-order counts, GMV, and SLA compliance, distorting totals and slightly biasing whichever hours/clusters happened to be duplicated.  
2. **Remove test records (`customer_id = test_01`, 30 rows):** All 30 QA rows are stamped `delivered` in `1.0` minute at store `S01` with `city = 'test'`, which would create a bogus third `"test"` city and artificially inflate Mumbai/`S01` SLA compliance while corrupting average delivery time.  
3. **Replace `city` via merge on `store_id` with `dark_stores.csv` and bring in `cluster`:** Without replacing `city`, six spelling variants (`Mumbai`, `mumbai`, `Mumbai` , `Bengaluru`, `Bangalore`, `bengaluru`) would split the two cities into six groups in SQL/pandas roll-ups, and cluster-level diagnosis would be impossible without `cluster`.  
4. **Filter to `status = 'delivered'` for the SLA denominator (excluding 660 cancelled orders):** Treating the 660 blank-`delivery_minutes` cancelled rows as late (or including them in the denominator) would misstate SLA compliance by up to `~2.7 pp` (`16,659 / 20,432 = 81.53%` instead of `84.26%`), conflating order cancellations with delivery-speed misses.

### A2

| Field | Specification |
| :---- | :---- |
| **Name** | 10-Minute SLA Compliance |
| **Definition** | Percentage of delivered orders that reached the customer doorstep in 10.0 minutes or less from order placement |
| **Question Answered** | What share of our completed deliveries are meeting the 10-minute promise, and how far are Mumbai and Bengaluru from target? |
| **Formula** | `(Count of delivered orders with delivery_minutes <= 10) ÷ (Count of delivered orders) × 100` |
| **Counted On** | Delivered orders only (`status = 'delivered'`; `19,772` orders; `660` cancelled orders tracked separately as cancellation rate) |
| **Cut By** | City, Week (1–4), Day-part / Hour, Dark-store cluster, Store (`S01`–`S16`), Product category |
| **Target** | **90.0%** in **every city** (Mumbai and Bengaluru tracked independently, never masked by a blended average) |
| **Starting Point** | **84.26%** network (**83.60%** Mumbai; **84.92%** Bengaluru) for 2–29 Nov 2026 |
| **Owner** | Regional Operations Director (accountable); City Operations Heads (Mumbai, Bengaluru) |
| **Source** | `orders_clean.csv` / SQLite `qc.db` (`orders_clean` table joined with `dark_stores.csv`) |

**Boundary sensitivity check (`delivery_minutes <= 10` vs `< 10`):**

| Rule | On-Time Orders | Delivered Orders | Compliance (%) | Diff vs Published |
| :---- | ----: | ----: | ----: | ----: |
| **`delivery_minutes <= 10` (published)** | **16,659** | 19,772 | **84.26%** (84.2555%) | — |
| `delivery_minutes < 10` | 16,486 | 19,772 | 83.38% (83.3805%) | −0.88 pp (−0.8750 pp) |

- **Orders sitting at exactly `10.0` minutes:** **`173` delivered orders** (`0.875%` of all delivered orders).  
- **Published version:** **`delivery_minutes <= 10` (`84.26%`)**, matching the brief's fixed promise definition (*"an order is on time when `delivery_minutes <= 10`"*).  
- **Why one symbol matters:** A single `<` instead of `<=` reclassifies 173 promised-on-time orders as late, dropping reported compliance by **0.88 percentage points**—enough to falsely trigger SLA alerts, shift weekly scorecards, and misstate bonus/penalty incentives across teams.

### A3

**Overall compliance (SQL vs Pandas agreement):**

| Method | Delivered | On-Time (`<= 10`) | Late (`> 10`) | Compliance (%) | Avg Minutes |
| :---- | ----: | ----: | ----: | ----: | ----: |
| **SQLite**  | 19,772 | 16,659 | 3,113 | **84.26%** | 7.68 |
| **Pandas (`analysis.py`)** | 19,772 | 16,659 | 3,113 | **84.26%** | 7.68 |
| **Agreement check** | Exact match | Exact match | Exact match | **0.00 pp diff** | **0.00 min diff** |

**Compliance by city (SQL vs Pandas exact match):**

| City | Delivered | On-Time | Late | Compliance (%) | Gap vs 90% Target | Orders Needed for 90% | Late GMV (INR) |
| :---- | ----: | ----: | ----: | ----: | ----: | ----: | ----: |
| **Mumbai** | 9,947 | 8,316 | 1,631 | **83.60%** | −6.40 pp | 637 | INR 6,45,765 |
| **Bengaluru** | 9,825 | 8,343 | 1,482 | **84.92%** | −5.08 pp | 500 | INR 5,93,725 |

*(Both cities agree to 2 decimal places between SQLite and pandas: `assert` passed in `analysis.py`.)*

**Compliance by week (`STRFTIME('%W', order_ts)` \= `44..47` mapped to Weeks `1..4`):**

| `STRFTIME('%W')` | Week | Dates (Nov 2026\) | Delivered | On-Time | Late | Compliance (%) |
| ----: | :---- | :---- | ----: | ----: | ----: | ----: |
| 44 | Week 1 | 2–8 Nov | 4,936 | 4,270 | 666 | **86.51%** |
| 45 | Week 2 | 9–15 Nov | 4,960 | 4,242 | 718 | **85.52%** |
| 46 | Week 3 | 16–22 Nov | 4,935 | 4,132 | 803 | **83.73%** |
| 47 | Week 4 | 23–29 Nov | 4,941 | 4,015 | 926 | **81.26%** |

**City × Week supplement (both cities deteriorated \~5+ pp in 3 weeks):**

| City | Week 1 (2–8 Nov) | Week 2 (9–15 Nov) | Week 3 (16–22 Nov) | Week 4 (23–29 Nov) | W1 → W4 Change |
| :---- | ----: | ----: | ----: | ----: | ----: |
| **Mumbai** | 86.18% | 84.82% | 82.79% | 80.68% | **−5.50 pp** |
| **Bengaluru** | 86.83% | 86.24% | 84.66% | 81.86% | **−4.97 pp** |

### A4

| Quadrant | Action Strategy | Stakeholders | Role & Why Placed Here |
| :---- | :---- | :---- | :---- |
| **High Influence / High Interest** | **Manage Closely** (weekly decision reviews, direct ownership) | **Regional Operations Director**; **City Operations Heads** (Mumbai & Bengaluru) | Own the 90% city SLA target, approve staffing shifts, micro-hub leases, and workflow changes. |
| **High Influence / Low Interest** | **Keep Satisfied** (concise monthly INR summary & risk flags) | **Finance** | Approves capex/opex budgets (peak-hour riders, Whitefield dark-store split, produce prep labour) and tracks INR credit/retention exposure. |
| **Low Influence / High Interest** | **Keep Informed** (daily/weekly operational drill-downs & playbooks) | **Dark-Store Managers** (`S01`–`S16`) | Execute peak shift rosters, pre-pack produce workflows, and store dispatch hygiene daily, with limited budget authority. |
| **Low Influence / Low Interest** *(execution partner — high interest in data quality, limited policy authority)* | **Monitor / Consult on Data** (automated pipeline alerts & schema SLAs) | **Data Team** | Maintains ETL deduplication, city-master joins, SQLite/warehouse refresh jobs, and dashboard reliability. |

**Ask / Need / Build row (Regional Operations Director):**

| Ask | Need | Build |
| :---- | :---- | :---- |
| "Find out why 10-minute SLA compliance is falling in Mumbai and Bengaluru, and recommend what to fix." | Identify the largest, statistically verified drivers of late orders (`> 10 min`) each week so budget and staffing target real root causes rather than guesswork. | Reproducible cleaning/SQL/pandas pipeline \+ weekly Tableau dashboard spec (`dashboard_spec.md`) \+ ranked 3-bottleneck decision memo with INR-framed actions. |

**Need sentence:**

> **The Regional Operations Director** needs to **review city, day-part, cluster, and city×category SLA breaches with excess late orders** **every Monday morning** so that **staffing, catchment, and fresh-prep fixes can restore both Mumbai and Bengaluru to at least 90.0% 10-minute compliance.**

## Part B: Segment and Diagnose

All figures below use the **`19,772` cleaned delivered orders** (`3,113` late orders `> 10 min`; overall late rate \= **`15.74%`** / `0.157445`; overall compliance \= **`84.26%`**).

### B1

| Day-Part (Hour Range) | Orders | Late Orders (`> 10m`) | Compliance (%) | Avg Minutes | Share of Orders | Share of Late Orders |
| :---- | ----: | ----: | ----: | ----: | ----: | ----: |
| Morning (07–10) | 3,509 | 274 | 92.19% | 7.00 | 17.75% | 8.80% |
| Midday (11–14) | 3,253 | 240 | 92.62% | 6.88 | 16.45% | 7.71% |
| Afternoon (15–18) | 3,739 | 268 | 92.83% | 6.85 | 18.91% | 8.61% |
| **Evening (19–21)** | **7,387** | **2,197** | **70.26%** | **8.98** | **37.36%** | **70.58%** |
| Night (22–23) | 1,884 | 134 | 92.89% | 6.86 | 9.53% | 4.30% |

**One-sentence comparison:** Every day-part outside Evening beats the 90% target comfortably at **92.19%–92.89%** compliance (\~6.85–7.00 min avg), whereas **Evening (19–21)** collapses to **70.26%** (8.98 min avg) and generates **70.58% (`2,197` / `3,113`)** of all late orders.

### B2

| City | Cluster | Orders | Late Orders | Late Rate (%) | Compliance (%) | Avg Dist (km) | Avg Min | Rank (1 \= Worst) |
| :---- | :---- | ----: | ----: | ----: | ----: | ----: | ----: | ----: |
| **Bengaluru** | **Whitefield** | 2,478 | **633** | **25.54%** | **74.46%** | **1.65** | **8.85** | **1** |
| Bengaluru | Koramangala | 2,473 | 289 | 11.69% | 88.31% | 0.92 | 7.25 | 2 |
| Bengaluru | Indiranagar | 2,399 | 276 | 11.50% | 88.50% | 0.92 | 7.30 | 3 |
| Bengaluru | HSR Layout | 2,475 | 284 | 11.47% | 88.53% | 0.92 | 7.25 | 4 |
| Mumbai | Lower Parel | 2,534 | 420 | 16.57% | 83.43% | 0.92 | 7.69 | 1 |
| Mumbai | Andheri West | 2,466 | 404 | 16.38% | 83.62% | 0.92 | 7.68 | 2 |
| Mumbai | Powai | 2,460 | 402 | 16.34% | 83.66% | 0.93 | 7.71 | 3 |
| Mumbai | Bandra | 2,487 | 405 | 16.28% | 83.72% | 0.91 | 7.69 | 4 |

**One-sentence takeaway:** **Whitefield** stands starkly apart—its `25.54%` late rate (`74.46%` compliance, `1.65 km` avg distance) is nearly **14 percentage points worse** than Bengaluru's other three clusters—whereas **the Mumbai ranks are NOT operationally meaningful** because all four Mumbai clusters sit inside a razor-thin `0.29 pp` band (`16.28%`–`16.57%` late rate, indistinguishable from random sampling noise).

### B3

| Product Category | Orders | Late Orders | Compliance (%) | Avg Minutes |
| :---- | ----: | ----: | ----: | ----: |
| **Fruits & Vegetables** *(weakest \#1)* | 3,874 | 772 | **80.07%** | 8.17 |
| **Ice Cream & Frozen** *(weakest \#2)* | 2,387 | 404 | **83.07%** | 7.77 |
| Personal Care & Household | 1,877 | 285 | 84.82% | 7.53 |
| Grocery & Staples | 5,429 | 784 | 85.56% | 7.54 |
| Dairy & Bakery | 2,912 | 409 | 85.95% | 7.49 |
| Snacks & Beverages | 3,293 | 459 | 86.06% | 7.52 |

**Confounding tests on the two weakest categories (`Fruits & Vegetables` and `Ice Cream & Frozen`):**

*Split by City (Compliance %):*

| Category | Bengaluru | Mumbai | Gap (MUM − BLR) |
| :---- | ----: | ----: | ----: |
| **Fruits & Vegetables** | 85.99% | **74.34%** | **−11.65 pp** |
| **Ice Cream & Frozen** | 81.89% | 84.23% | \+2.34 pp |

*Split by Evening (19–21) vs Other Hours (Compliance %):*

| Category | Evening (19–21) | Other Hours (07–18, 22–23) | Evening Share of Orders |
| :---- | ----: | ----: | ----: |
| **Fruits & Vegetables** | **61.35%** | **88.77%** | — |
| **Ice Cream & Frozen** | 72.34% | **93.67%** | **49.69%** *(vs 36.62% Grocery)* |

**Two-sentence verdict:** **`Fruits & Vegetables` survives both splits as a real Mumbai-specific weakness**: Mumbai sits at `74.34%` (vs `85.99%` in Bengaluru, `−11.65 pp`) and still misses the 90% target off-peak (`88.77%` combined, and `84.37%` in Mumbai off-peak). By contrast, **`Ice Cream & Frozen` does NOT survive the Evening-vs-other-hours split**—it scores **`93.67%` outside Evening** (and `72.34%` during Evening, matching peers), proving its weak headline number (`83.07%`) is a **time-of-day mix illusion** caused by **`49.69%`** of its orders landing during Evening (`19–21`) vs `36.62%` for `Grocery & Staples`.

### B4

**Formula:** `excess late orders = late orders in segment − (orders in segment × overall late rate)`  
**Overall late rate:** `3,113 ÷ 19,772 = 0.157445` (`15.74%`).

| Family Winner | Segment | Orders | Late Orders | Compliance (%) | Expected Late | Excess Late Orders |
| :---- | :---- | ----: | ----: | ----: | ----: | ----: |
| Day-part (\#1) | **Evening (19–21)** | 7,387 | 2,197 | 70.26% | 1,163.05 | **\+1,033.95** |
| Cluster (\#1) | **Whitefield** | 2,478 | 633 | 74.46% | 390.15 | **\+242.85** |
| City × Category (\#1) | **Mumbai \| Fruits & Vegetables** | 1,968 | 505 | 74.34% | 309.85 | **\+195.15** |

*(Runner-ups for context: next-highest day-part is Night at `−162.63`; next-highest cluster is Lower Parel at `+21.03`; next-highest city×category is Bengaluru \| Ice Cream & Frozen at `+27.84`. All three top winners dominate their families by roughly an order of magnitude\!)*

**Ranked Top 3 Bottlenecks:**

1. **Rank 1 — Evening (19–21) \[Day-part family\]**  
     
   - **Figures:** `7,387` orders · `70.26%` compliance · **`+1,033.95` excess late orders** (`2,197` actual late vs `1,163.05` expected; `INR 8,71,155` late GMV).  
   - **Pattern:** Between 19:00 and 21:59 across both cities, compliance collapses by over 22 pp versus the rest of the day and drives **100% of the Week 1 → Week 4 deterioration** (W1 `75.81%` → W4 `64.91%`).  
   - **Hypothesis:** Rapidly rising post-office/dinner-hour order density overwhelms fixed dark-store picking stations and rider shift capacity, creating compounding queue delays that worsen each week as peak demand grows.

   

2. **Rank 2 — Whitefield Cluster \[Cluster family, Bengaluru `S15`/`S16`\]**  
     
   - **Figures:** `2,478` orders · `74.46%` compliance · **`+242.85` excess late orders** (`633` actual late vs `390.15` expected; `INR 2,44,905` late GMV).  
   - **Pattern:** Whitefield underperforms Bengaluru's other three clusters by nearly 14 pp across every hour of the day—missing target even off-peak—because its orders average **`1.65 km`** versus **`0.92 km`** elsewhere (+79% travel distance).  
   - **Hypothesis:** Two dark stores (`S15` and `S16`) are stretched across an oversized IT-corridor catchment radius, pushing baseline travel time past what a 10-minute promise can absorb even without congestion.

   

3. **Rank 3 — Mumbai \| Fruits & Vegetables \[City × Category family\]**  
     
   - **Figures:** `1,968` orders · `74.34%` compliance · **`+195.15` excess late orders** (`505` actual late vs `309.85` expected; `INR 2,01,535` late GMV).  
   - **Pattern:** Mumbai `Fruits & Vegetables` lags Bengaluru `Fruits & Vegetables` by `11.65 pp` and is the **only city-category failing the 90% target off-peak (`84.37%`)**, plunging to `53.38%` during Evening peak.  
   - **Hypothesis:** Manual produce picking, weighing, quality inspection, and bagging at Mumbai dark stores add extra handling minutes per order that Bengaluru stores avoid (e.g., due to tighter floor layout or lack of pre-weighed crates).

### B5

**Formulas:** `gap = mean₁ − mean₂`; `SE = √(s₁²/n₁ + s₂²/n₂)` (sample SDs); `95% CI = gap ± 1.96 × SE`.

| Test | Segment (n₁, mean₁, s₁) | Comparison (n₂, mean₂, s₂) | Gap (min) | SE (min) | 95% CI (min) | Includes 0? |
| :---- | :---- | :---- | ----: | ----: | ----: | :---- |
| **B4 \#1** | Evening 19–21 (`7,387`, `8.981`, `2.922`) | All other day-parts (`12,385`, `6.904`, `2.084`) | **\+2.077** | 0.0388 | **\[+2.001, \+2.153\]** | **No** (real delay) |
| **B4 \#2** | Whitefield (`2,478`, `8.853`, `2.571`) | All other 7 clusters (`17,294`, `7.512`, `2.596`) | **\+1.342** | 0.0553 | **\[+1.233, \+1.450\]** | **No** (real delay) |
| **B4 \#3** | Mumbai F\&V (`1,968`, `8.757`, `2.508`) | Other MUM categories (`7,979`, `7.431`, `2.632`) | **\+1.326** | 0.0638 | **\[+1.201, \+1.451\]** | **No** (real delay) |
| **Control A** | Ice Cream & Frozen — **All hours** (`2,387`, `7.773`, `2.779`) | Grocery & Staples — **All hours** (`5,429`, `7.543`, `2.604`) | **\+0.230** | 0.0670 | **\[+0.098, \+0.361\]** | **No** *(confounded\!)* |
| **Control B** | Ice Cream & Frozen — **Outside Evening** (`1,201`, `6.672`, `2.046`) | Grocery & Staples — **Outside Evening** (`3,441`, `6.782`, `2.056`) | **−0.110** | 0.0687 | **\[−0.245, \+0.024\]** | **Yes** *(no delay\!)* |

*(All `n`, sample mean, sample SD `ddof=1`, `SE`, and `95% CI` values verified verbatim from `outputs/part_abc_results.json`.)*

**What each interval says:**

- All three **B4 top bottleneck patterns** exclude zero comfortably—each is `+1.33 min` to `+2.08 min` slower than its peer baseline, confirming genuine, statistically solid operational delays.  
- The **Ice Cream & Frozen vs Grocery & Staples** pair is a textbook confounding check: **across all hours**, the interval `[+0.098, +0.361]` excludes zero and makes Ice Cream look `0.23 min` slower; **once Evening (19–21) is removed**, the interval `[−0.245, +0.024]` **includes zero** (point estimate even tilts slightly faster at `−0.110 min`). Therefore, **Ice Cream & Frozen is NOT a bottleneck**—it only appears slow because nearly half of its demand (`49.69%`) arrives during the congested 19:00–21:59 dinner/dessert rush, so **do not spend capex on freezer bays or insulated packing redesign**.

## Part C: Dashboard Specification 

### C1

| \# | Worksheet | Question Answered | Chart Type | Columns Shelf | Rows Shelf | Marks (Colour) | Filters | Values the View Shows |
| ----: | :---- | :---- | :---- | :---- | :---- | :---- | :---- | :---- |
| 1 | **SLA Compliance Big Number** | Are we hitting the 90.0% 10-minute delivery target right now? | KPI Big Number (BAN) with Reference Band / Target Label | *(None — single summary card)* | *(None — single summary card)* | Text mark: `SLA Compliance %` (`SUM([On Time]) / SUM([Delivered])`), secondary text: `Gap vs 90%`, `Delivered Orders`, `Late Orders`. Colour: `#0C831F` green if `>= 90.0%`, `#DC2626` red if `< 90.0%`. | `status = 'delivered'`; Global `City` filter; `Date Range` (`2–29 Nov 2026`) | All cities: **84.26%** (`−5.74 pp` vs 90% target; `19,772` delivered, `3,113` late). When filtered: **Mumbai 83.60%** (`1,631` late); **Bengaluru 84.92%** (`1,482` late). |
| 2 | **Compliance by Week** | Is SLA compliance improving or deteriorating week over week? | Line Chart with 90% Dashed Reference Line | `Week` (`Week 1` to `Week 4`, derived from `STRFTIME('%W') - 43`, discrete) | `SLA Compliance %` (continuous, axis fixed 75%–95%) | Line \+ Circle markers. Colour: `City` (`Mumbai` \= `#1D4ED8` blue, `Bengaluru` \= `#D97706` amber). Optional secondary view/label shows `All Cities`. Reference line at **90.0%**. | `status = 'delivered'`; Global `City` filter | Overall: **Wk 1: 86.51%**, **Wk 2: 85.52%**, **Wk 3: 83.73%**, **Wk 4: 81.26%**. Mumbai: **86.18% → 84.82% → 82.79% → 80.68%**. Bengaluru: **86.83% → 86.24% → 84.66% → 81.86%**. |
| 3 | **Compliance by Day-Part** | Which hours of the day break the 10-minute promise? | Horizontal or Vertical Bar Chart with 90% Reference Line | `Day-Part` (sorted chronologically: `Morning (07-10)`, `Midday (11-14)`, `Afternoon (15-18)`, `Evening (19-21)`, `Night (22-23)`) | `SLA Compliance %` (continuous, axis 0%–100%) | Bar mark. Colour: Calculated field `IF [SLA Compliance %] >= 0.90 THEN 'At/Above Target' ELSE 'Below Target' END` (Green `#0C831F` vs Red `#DC2626`). Label: `%`, `Orders`, `Late Orders`. | `status = 'delivered'`; Global `City` filter | **Morning (07–10): 92.19%** (`3,509` orders, `274` late); **Midday (11–14): 92.62%** (`3,253`, `240` late); **Afternoon (15–18): 92.83%** (`3,739`, `268` late); **Evening (19–21): 70.26%** (`7,387`, `2,197` late — **red**); **Night (22–23): 92.89%** (`1,884`, `134` late). |
| 4 | **Compliance by Cluster** | Which dark-store clusters miss target and contribute the most excess late orders? | Sorted Horizontal Bar Chart with 90% Reference Line | `SLA Compliance %` (continuous, axis 0%–100%) | `Cluster` (sorted ascending by `SLA Compliance %` / descending by `Excess Late Orders`) | Bar mark. Colour: **Green** (`#0C831F`) if `>= 90.0%`, **Red** (`#DC2626`) if `< 90.0%`. Label: `SLA %`, `Excess Late Orders`, `Avg Dist (km)`. Tooltip includes `Late GMV (INR)`. | `status = 'delivered'`; Global `City` filter; **Top-N filter** driven by `Top-N Clusters` parameter (default `5`, ranked by `Excess Late Orders` desc) | All 8 clusters (all red `< 90%`): **Whitefield 74.46%** (`+242.85` excess, `1.65 km`), **Lower Parel 83.43%** (`+21.03`), **Andheri West 83.62%** (`+15.74`), **Powai 83.66%** (`+14.69`), **Bandra 83.72%** (`+13.43`), **Koramangala 88.31%** (`−100.36`), **Indiranagar 88.50%** (`−101.71`), **HSR Layout 88.53%** (`−105.68`). Default Top-5 shows Whitefield through Bandra. |
| 5 | **Compliance by Category** | Which product categories miss target — and is the weakness real across cities/hours? | Horizontal Bar Chart with 90% Reference Line *(plus optional City breakdown on tooltip/colour)* | `SLA Compliance %` (continuous, axis 65%–95%) | `Category` (sorted ascending by `SLA Compliance %`) | Bar mark. Colour: `City` (`Mumbai` `#1D4ED8` vs `Bengaluru` `#D97706`) when `All Cities` selected so Mumbai F\&V jumps out, or target status (`Red < 90%` / `Green >= 90%`) in single-city view. Label: `SLA %`, `Late Orders`. | `status = 'delivered'`; Global `City` filter; optional `Day-Part` cross-filter via dashboard action | Overall: **Fruits & Vegetables 80.07%** (`772` late; MUM **74.34%**, BLR **85.99%**), **Ice Cream & Frozen 83.07%** (`404` late; off-peak **93.67%**), **Personal Care & Household 84.82%** (`285`), **Grocery & Staples 85.56%** (`784`), **Dairy & Bakery 85.95%** (`409`), **Snacks & Beverages 86.06%** (`459`). |

- `Is On Time`: `IF [delivery_minutes] <= 10 THEN 1 ELSE 0 END`  
- `Is Late`: `IF [delivery_minutes] > 10 THEN 1 ELSE 0 END`  
- `SLA Compliance %`: `SUM([Is On Time]) / COUNT([order_id])` *(filtered to `status = 'delivered'`)*  
- `Target Status`: `IF [SLA Compliance %] >= 0.90 THEN "At/Above Target" ELSE "Below Target" END`  
- `Excess Late Orders`: `SUM([Is Late]) - COUNT([order_id]) * ATTR({FIXED : SUM([Is Late]) / COUNT([order_id])})` *(network late rate \= `15.74%`; swap `FIXED` scope to `City` if the director wants within-city excess)*  
- `Day-Part`: `IF DATEPART('hour',[order_ts]) <= 10 THEN 'Morning (07-10)' ELSEIF DATEPART('hour',[order_ts]) <= 14 THEN 'Midday (11-14)' ELSEIF DATEPART('hour',[order_ts]) <= 18 THEN 'Afternoon (15-18)' ELSEIF DATEPART('hour',[order_ts]) <= 21 THEN 'Evening (19-21)' ELSE 'Night (22-23)' END`

### C2

#### 1\. Global Filter — `City`

- **Control type:** Single-value dropdown list (`(All)`, `Bengaluru`, `Mumbai`), default `(All)`.  
- **Scope:** **Apply to Worksheets → All Using This Data Source** (Worksheets 1, 2, 3, 4, and 5 update synchronously; note: `Excess Late Orders` baseline stays anchored via `{FIXED}` so numbers remain comparable to the network 15.74% late rate, clearly noted in the tooltip).  
- **Companion action filter:** Clicking a `Day-Part` bar (Worksheet 3\) cross-filters Worksheets 1, 4, and 5 so heads can immediately test whether `Ice Cream & Frozen` recovers outside `Evening (19-21)` (`83.07%` → `93.67%`).

#### 2\. Parameter — `Top-N Clusters`

- **Name:** `Top-N Clusters`  
- **Data type:** Integer  
- **Allowable values:** Range — Minimum `3`, Maximum `8`, Step size `1`  
- **Current (default) value:** `5`  
- **Binding:** Applied as a Top-N filter on the `Cluster` pill in **Worksheet 4 (Compliance by Cluster)**: `By field → Top [Top-N Clusters] by [Excess Late Orders] (Sum/Calc, Descending)`. Default `5` displays `Whitefield` (`+242.85`), `Lower Parel` (`+21.03`), `Andheri West` (`+15.74`), `Powai` (`+14.69`), and `Bandra` (`+13.43`), keeping the worst five clusters visible without cluttering the canvas while letting ops heads expand to all `8` or focus on the top `3`.

#### 3\. Three Annotations (Mark, Point, Area)

| Type | Worksheet & Target | Exact Verbatim Annotation Text | Exact Values Referenced |
| :---- | :---- | :---- | :---- |
| **Mark Annotation** | **Worksheet 4 — Compliance by Cluster**, attached directly to the **`Whitefield`** bar | `"Whitefield outlier: 74.46% compliance (633 late, +242.85 excess late orders). Avg distance is 1.65 km vs 0.92 km at every other cluster — 14.0 pp below rest of Bengaluru (88.44%)."` | `74.46%`, `633` late, `+242.85` excess late orders, `1.65 km` vs `0.92 km`, `88.44%` rest of BLR |
| **Point Annotation** | **Worksheet 2 — Compliance by Week**, anchored at `(Week 4, 80.68%)` on the **Mumbai** line *(with note on both cities)* | `"Week 4 trough: Mumbai hit 80.68% (−5.50 pp vs Week 1's 86.18%) and Bengaluru fell to 81.86% (−4.97 pp vs 86.83%). Decline is entirely inside Evening 19–21."` | Mumbai W4 `80.68%` / W1 `86.18%` (`−5.50 pp`); Bengaluru W4 `81.86%` / W1 `86.83%` (`−4.97 pp`) |
| **Area Annotation** | **Worksheet 3 — Compliance by Day-Part**, shaded subtle light-red band behind the **`Evening (19–21)`** column *(or bar box spanning `70.26%` vs `90%` target)* | `"Evening crunch zone (19:00–21:59): 7,387 orders (37.4% of volume) produce 2,197 late orders — 70.6% of all misses (+1,033.95 excess). All other hours beat 90% (92.19%–92.89%)."` | `7,387` orders (`37.36%`), `2,197` late (`70.58%` of `3,113`), `+1,033.95` excess, off-peak range `92.19%–92.89%` |

### C3

#### Placement Order on a `1200 × 768` Fixed Canvas

| Order | Zone (`x, y, w × h` px) | Component | One-Line Reason for Placement |
| ----: | :---- | :---- | :---- |
| 1 | Header strip (`0, 0, 1200 × 56`) | Title Banner ("Blinkit Regional 10-Min SLA Control Tower"), Subtitle (`2–29 Nov 2026 · INR · Synthetic`), Last Refresh Timestamp | Anchors scope, period, currency, and data freshness before any metric is read. |
| 2 | Top-left (`16, 68, 280 × 120`) | **Worksheet 1: SLA Compliance Big Number (BAN)** | Delivers the single go/no-go verdict (**84.26% vs 90.0% target**) at the top-left F-pattern entry point. |
| 3 | Top-center/right (`308, 68, 620 × 120`) | Compact Context KPI Strip (`Mumbai 83.60%`, `Bengaluru 84.92%`, `Late GMV: INR 12,39,490`, `Cancelled: 3.23%`) | Separates city-level accountability and tracks cancellations without contaminating the SLA denominator. |
| 4 | Top-right (`940, 68, 244 × 120`) | **Global Filter & Parameter Box** (`City` dropdown \+ `Top-N Clusters` slider, default `5`) | Keeps all global controls grouped beside the KPI header so heads can slice before reading charts. |
| 5 | Middle-left (`16, 204, 580 × 268`) | **Worksheet 2: Compliance by Week** (with Week 4 point annotation) | Shows the urgent trend ("why now?") immediately under the headline gap before breaking down causes. |
| 6 | Middle-right (`608, 204, 576 × 268`) | **Worksheet 3: Compliance by Day-Part** (with Evening area annotation) | Surfaces the \#1 root cause (**Evening 19–21: 70.26%**) directly opposite the trend so the eye connects trend to peak. |
| 7 | Bottom-left (`16, 486, 580 × 266`) | **Worksheet 4: Compliance by Cluster** (Top-N, green/red, Whitefield mark annotation) | Moves from *when* to *where* — pinpoints the \#2 structural bottleneck (**Whitefield 74.46%**). |
| 8 | Bottom-right (`608, 486, 576 × 266`) | **Worksheet 5: Compliance by Category** (with Mumbai F\&V highlighted \+ cross-filter from Day-Part) | Completes *what* — isolates \#3 (**Mumbai F\&V 74.34%**) and lets heads verify Ice Cream's confounding via click-filter. |

#### Recommended Refresh Frequency & Cost Rationale

- **Recommended refresh:** **Daily batch extract at 06:00 IST** (covering previous day 07:00–23:59 orders, with **Monday 06:00 IST** locking the prior week for the Director's weekly review).  
- **Why NOT real-time (cost rationale):** This dashboard supports **tactical/weekly decisions**—adjusting evening shift rosters, auditing Mumbai produce prep workflows, and planning a Whitefield micro-hub—none of which change minute-by-minute. Running a live-connected real-time streaming pipeline on Tableau would require continuous CDC ingestion, an always-on hot compute warehouse, and high-frequency dashboard query credits, multiplying cloud/BI compute costs (often **5×–10×** a scheduled daily extract, roughly **INR 1.5–4.0 lakh/month** higher at multi-city scale) with **zero incremental decision value**—whereas operational live-dispatch alerts belong inside the store dispatch app, not on a regional executive BI board.

## Part D: AI-Assisted Analysis with Verification

### D1

**Task:** Perform a first read of `orders_raw.csv` to assess data quality and baseline 10-minute delivery compliance.

**Context:** Columns and types: `order_id` (text), `customer_id` (text), `store_id` (text), `city` (text), `order_ts` (timestamp), `category` (text), `items` (int), `order_value_inr` (int, INR), `distance_km` (float), `delivery_minutes` (float, blank when cancelled), `status` (text: `delivered` or `cancelled`). An order is on time when `status = 'delivered'` and `delivery_minutes <= 10`.

**Constraints:** Use only the listed columns. Compute every figure with code; do not estimate. List assumptions instead of guessing. Explicitly state when a requested number cannot be computed from these columns.

**Format:** Return five sections: (1) row count, column list, and min/max `order_ts` date range; (2) compact column profile (dtype, nulls, sample values); (3) data-quality issues (duplicates, test IDs, spelling variants, outliers); (4) three headline numbers with the exact code used; (5) clarifying questions for the data owner.

### D2

| \# | Quoted Claim | Correct Statement / Figure | Proof (Query or Pandas Line) | Error Type |
| ----: | :---- | :---- | :---- | :---- |
| 1 | `"The file holds 20,702 orders from 2 to 29 November 2026."` | `20,702` is **raw rows**, not unique orders. Removing `240` exact duplicate rows and `30` `test_01` test rows leaves **`20,432` real orders** (`19,772` delivered, `660` cancelled). The date range (`2026-11-02` to `2026-11-29`) is accurate. | `raw.duplicated().sum()` → `240`; `(raw['customer_id']=='test_01').sum()` → `30`; `len(raw.drop_duplicates().query("customer_id!='test_01'"))` → `20432` | Dirty-count / deduplication error |
| 2 | `"Mumbai delivered 3,380 orders."` | Mumbai delivered **`9,947` orders**. `3,380` counts only the literal string `'Mumbai'` and silently drops `'mumbai'` and `'Mumbai '` (trailing space). | `raw.loc[(raw['city']=='Mumbai')&(raw['status']=='delivered')].shape[0]` → `3380`; `cln.loc[(cln['city']=='Mumbai')&(cln['status']=='delivered')].shape[0]` → `9947` | String-standardisation / city-spelling bug |
| 3 | `"Average customer satisfaction is 4.2 out of 5 across all clusters."` | **Cannot be computed.** Neither `orders_raw.csv` nor `dark_stores.csv` contains any customer satisfaction or rating column. | `list(raw.columns)` → `['order_id','customer_id','store_id','city','order_ts','category','items','order_value_inr','distance_km','delivery_minutes','status']` | Hallucinated column / fabricated metric |
| 4 | `"The average delivery takes 7.7 minutes, so the 10-minute promise is met for almost every order."` | Mean time is `7.68` min, **yet `3,113` of `19,772` delivered orders (`15.74%`) miss the 10-minute promise** (compliance is **`84.26%`**, below the `90%` target; P90 is `11.0` min). | `d=cln.query("status=='delivered'"); (d.delivery_minutes.mean(), (d.delivery_minutes>10).sum(), (d.delivery_minutes<=10).mean()*100, d.delivery_minutes.quantile(0.9))` → `(7.68, 3113, 84.26, 11.0)` | Average-hides-the-tail (distribution fallacy) |
| 5 | `"The fastest delivery took 1.0 minute, a new record."` | All `30` rows at `1.0` minute are **`test_01` test records**. After cleaning, the fastest real delivered order took **`2.6` minutes**. | `raw.loc[raw['delivery_minutes']==1.0,'customer_id'].value_counts()` → `{'test_01': 30}`; `cln.loc[cln['status']=='delivered','delivery_minutes'].min()` → `2.6` | Test-record contamination |
| 6 | `"Compliance fell from 86.5% in week 1 to 81.3% in week 4, a 12-point drop."` | `86.51% − 81.26%` is a **`5.25` percentage-point drop** (`5.2 pp` rounded), **not 12 points** — exaggerated by more than 2×. | `d.assign(wk=pd.to_datetime(d.order_ts).dt.strftime('%W').astype(int)-43).groupby('wk').apply(lambda g:(g.delivery_minutes<=10).mean()*100)` → W1 `86.51`, W4 `81.26`, diff `5.25` | Arithmetic / subtraction error |
| 7 | `"Late deliveries are caused by a shortage of riders."` | **Cause unknown.** Neither file contains rider headcount, shift rosters, dispatch wait, or traffic data, so a rider shortage cannot be claimed from these CSVs. | `[c for c in raw.columns if 'rider' in c.lower() or 'staff' in c.lower()]` → `[]` | Unsupported causal claim |
| 8 | `"Delays are skyrocketing everywhere, so the worst cluster should be closed."` | **False premise and destructive action.** Off-peak compliance holds flat at **`92.60%`** (every non-Evening day-part is `92.19%–92.89%`), and Bengaluru's other 3 clusters average **`88.44%`**. Delays concentrate in Evening (`19–21`), Whitefield's `1.65 km` radius, and Mumbai `Fruits & Vegetables`. Closing Whitefield forfeits **`2,478` delivered orders (`INR 9,76,530` GMV)**. | `cln.query("status=='delivered' and cluster=='Whitefield'")['order_value_inr'].sum()` → `976530`; off-peak `(d.loc[~pd.to_datetime(d.order_ts).dt.hour.between(19,21),'delivery_minutes']<=10).mean()*100` → `92.60` | Over-generalisation & unjustified recommendation |

### D3

Output of `python pipeline.py`:

```
=== RECONCILIATION (check) ===
Raw rows                             20,702
Exact duplicate rows removed            240
Test records removed (test_01)           30
Rows after cleaning                  20,432
  Cancelled (excl. from SLA)            660
  Delivered (SLA denominator)        19,772
Status: PASS

=== SUMMARY (summarize) ===
Overall: 16,659 / 19,772 on time (84.26%), 3,113 late

By city:
     city  delivered  on_time  late  compliance_pct
   Mumbai       9947     8316  1631           83.60
Bengaluru       9825     8343  1482           84.92

Worst cluster: Whitefield (Bengaluru) — 74.46% compliance, 633 late / 2478 delivered, avg distance 1.65 km
```

## Part E: Decision, Explainer, Extension and Quality

### E1

**To:** Regional Operations Director  
**From:** Regional Operations Analytics  
**Period:** 2–29 November 2026 (19,772 delivered orders; 660 cancelled excluded)

#### Decision Required

Approve three targeted pilots to close a 5.74 pp network shortfall against the 90.0% city target (Mumbai: 83.60% vs 90.0%, −6.40 pp; Bengaluru: 84.92% vs 90.0%, −5.08 pp).

#### What We Found

Compliance fell 5.25 pp from Week 1 (86.51%) to Week 4 (81.26%). Late orders total 3,113 (15.74% of delivered orders, INR 12,39,490 GMV). Three patterns account for the largest excess late orders above the 15.74% network late rate, and all three Welch 95% confidence intervals exclude zero.

One apparent bottleneck is **not** real: **Ice Cream & Frozen** looks second-weakest overall (83.07% vs 85.56% for Grocery & Staples; \+0.230 min, 95% CI \[+0.098, \+0.361\]), but 49.69% of its orders fall in Evening (19–21) versus 36.62% for Grocery. Outside Evening, Ice Cream scores 93.67% versus 92.60% for all off-peak orders (−0.110 min vs Grocery, 95% CI \[−0.245, \+0.024\], includes zero). Do not invest in frozen handling.

#### Evidence

| Pattern | Orders | Late | Compliance vs Benchmark | Excess Late | Mean Gap vs Benchmark (95% CI) | Cause |
| :---- | ----: | ----: | :---- | ----: | :---- | :---- |
| **1\. Evening (19–21), both cities** | 7,387 | 2,197 | 70.26% vs 92.60% off-peak (−22.34 pp) | \+1,033.95 | \+2.077 min vs other day-parts `[+2.001, +2.153]` | Cause unknown |
| **2\. Whitefield cluster (Bengaluru)** | 2,478 | 633 | 74.46% vs 88.44% other 3 BLR clusters (−13.98 pp) | \+242.85 | \+1.342 min vs other 7 clusters `[+1.233, +1.450]` | High distance (1.65 km vs 0.92 km); why radius is wide is cause unknown |
| **3\. Mumbai \| Fruits & Vegetables** | 1,968 | 505 | 74.34% vs 85.99% BLR F\&V (−11.65 pp) & 85.89% other MUM cats | \+195.15 | \+1.326 min vs other MUM cats `[+1.201, +1.451]` | Cause unknown |

#### Recommendation

- **Audit** Evening (19–21) pick, pack, and dispatch bottlenecks across all 16 stores — *City Operations Heads*, due **7 Dec 2026**.  
- **Scope** a catchment split or satellite hub in Whitefield to reduce the 58.1% of orders travelling over 1.5 km (vs 14.2% elsewhere) — *Bengaluru Head & Finance*, due **18 Dec 2026**.  
- **Inspect** Mumbai Fruits & Vegetables preparation steps in `S01`–`S08` against Bengaluru stores — *Mumbai Head & Store Managers*, due **11 Dec 2026**.  
- **Deploy** the daily-refresh Tableau dashboard specified in `dashboard_spec.md` — *Data Team*, due **14 Dec 2026**.

#### Next Steps

Review audit findings on **21 Dec 2026** before committing capex or shift budgets. Monitor compliance weekly against 90.0% per city, not as a blended average.

#### Limitations

These synthetic CSVs record total `delivery_minutes` only — no rider counts, traffic, weather, or stage timestamps exist. Therefore exact operational drivers of Evening peak and Mumbai produce delays are **cause unknown** until field audits complete. Closing Whitefield would forfeit 2,478 delivered orders (INR 9,76,530 GMV) and is rejected.

### E2

**What "84% compliance" means:** Out of every 100 orders your store delivers, about **84 arrive in 10 minutes or less**, and about **16 arrive late**. Our target is **90 out of 100**. Cancelled orders are counted separately, never mixed into this score.

**Why an average under 8 minutes does not answer the promise:** Averages hide slow orders. If one order takes **5 minutes** and another takes **12 minutes**, the average is **8.5 minutes**—yet half your customers waited past 10 minutes\! Our **7.7-minute** average sounds safe, yet **16% of delivered orders** still miss the promise during the 19:00–21:59 rush.

**What a 95% interval tells you:** Random weekly bumps can make one snapshot look lucky or unlucky. A 95% interval shows the **plausible range for the true gap** between two groups. When that range **stays above zero** (Evening vs daytime: \+2.0 to \+2.2 minutes), the delay is real. When it **crosses zero** (Ice Cream vs Grocery outside Evening), there is no real difference.

### E3.

| Scope | Distance Bucket | Delivered Orders | Share of Scope | Late Orders | Compliance (%) | Avg Minutes |
| :---- | :---- | ----: | ----: | ----: | ----: | ----: |
| **All 8 clusters** | Under 1.0 km | 10,339 | 52.29% | 926 | **91.04%** | 6.80 |
| All 8 clusters | 1.0 to 1.5 km | 5,545 | 28.04% | 997 | **82.02%** | 8.15 |
| All 8 clusters | Over 1.5 km | 3,888 | 19.66% | 1,190 | **69.39%** | 9.36 |
| **Excluding Whitefield** | Under 1.0 km | 10,023 | 57.96% | 894 | **91.08%** | 6.78 |
| Excluding Whitefield | 1.0 to 1.5 km | 4,822 | 27.88% | 889 | **81.56%** | 8.19 |
| Excluding Whitefield | Over 1.5 km | 2,449 | 14.16% | 697 | **71.54%** | 9.16 |

**Conclusion:** **Yes — distance is a bottleneck in its own right.** Even after removing Whitefield completely, orders `Under 1.0 km` beat the 90% target (**91.08%**), while compliance drops **9.52 pp** in `1.0 to 1.5 km` (**81.56%**) and **19.54 pp** in `Over 1.5 km` (**71.54%**). Whitefield performs worst overall (`74.46%`) because **58.1%** (`1,439 / 2,478`) of its orders sit `Over 1.5 km` versus **14.2%** (`2,449 / 17,294`) across the other seven clusters.

### E4

### 

| Tool | Task | Prompt Summary | What It Got Wrong | What You Changed |
| :---- | :---- | :---- | :---- | :---- |
| Claude | Conceptualisation & SQL code Verification | How to approach the task and Validating `a3.sql`, `b1.sql`, `b2.sql` | Error in the code written in `b1.sql` | Replaced corrected code |
| Antigravity | Part B5 table writing | Summarise Welch 95% CIs into `report_part_a_b.md` | Rounded off the Values | Corrected with exact 3-decimal figures |
| Antigravity | Part C | Initial idea of dashboard and formulation | \- | Validated & Executed `dashboard_spec.md`  |
| Antigravity  | Part D & E  | Writing part E & formulating part D | Error in `Pipeline.py` | Replaced corrected code |
| Antigravity | Reporting & Generating README docs file | Gave the whole code & project resource to draft  | \- | Validated and executed `README.md` |

### E5. Engineering & Documentation Quality Checklist

- [x] **README answers in order and labelled:** Master [README.md](http://README.md) compiles **Parts A–E (`A1–A4`, `B1–B5`, `C1–C3`, `D1–D3`, `E1–E5`)** in order and clearly labelled.  
- [x] **Clean repository layout:** Root scripts (`make_data.py`, `clean.py`, `analysis.py`, [`pipeline.py`](http://pipeline.py)), `sql/` (`a3.sql`, `b1.sql`, `b2.sql`), docs (`README.md`, `dashboard_spec.md`).  
- [x] **Clean sequential run without edits:** `python make_data.py` → `python clean.py` → `python pipeline.py` executed and verified.  
- [x] **Every SQL file opens with a comment naming the question it answers:** Verified on all 3 files inside `sql/`.  
- [x] **No secrets, no unused code, zero dollar signs:** Verified programmatically across all `.py`, `.sql`, `.md` files.
