# Regional Operations Tableau Dashboard Specification (Part C)

## C1. Five Worksheets (4 marks)

| # | Worksheet | Question Answered | Chart Type | Columns Shelf | Rows Shelf | Marks (Colour) | Filters | Values the View Shows |
|---:|---|---|---|---|---|---|---|---|
| 1 | **SLA Compliance Big Number** | Are we hitting the 90.0% 10-minute delivery target right now? | KPI Big Number (BAN) with Reference Band / Target Label | *(None — single summary card)* | *(None — single summary card)* | Text mark: `SLA Compliance %` (`SUM([On Time]) / SUM([Delivered])`), secondary text: `Gap vs 90%`, `Delivered Orders`, `Late Orders`. Colour: `#0C831F` green if `>= 90.0%`, `#DC2626` red if `< 90.0%`. | `status = 'delivered'`; Global `City` filter; `Date Range` (`2–29 Nov 2026`) | All cities: **84.26%** (`−5.74 pp` vs 90% target; `19,772` delivered, `3,113` late). When filtered: **Mumbai 83.60%** (`1,631` late); **Bengaluru 84.92%** (`1,482` late). |
| 2 | **Compliance by Week** | Is SLA compliance improving or deteriorating week over week? | Line Chart with 90% Dashed Reference Line | `Week` (`Week 1` to `Week 4`, derived from `STRFTIME('%W') - 43`, discrete) | `SLA Compliance %` (continuous, axis fixed 75%–95%) | Line + Circle markers. Colour: `City` (`Mumbai` = `#1D4ED8` blue, `Bengaluru` = `#D97706` amber). Optional secondary view/label shows `All Cities`. Reference line at **90.0%**. | `status = 'delivered'`; Global `City` filter | Overall: **Wk 1: 86.51%**, **Wk 2: 85.52%**, **Wk 3: 83.73%**, **Wk 4: 81.26%**. Mumbai: **86.18% → 84.82% → 82.79% → 80.68%**. Bengaluru: **86.83% → 86.24% → 84.66% → 81.86%**. |
| 3 | **Compliance by Day-Part** | Which hours of the day break the 10-minute promise? | Horizontal or Vertical Bar Chart with 90% Reference Line | `Day-Part` (sorted chronologically: `Morning (07-10)`, `Midday (11-14)`, `Afternoon (15-18)`, `Evening (19-21)`, `Night (22-23)`) | `SLA Compliance %` (continuous, axis 0%–100%) | Bar mark. Colour: Calculated field `IF [SLA Compliance %] >= 0.90 THEN 'At/Above Target' ELSE 'Below Target' END` (Green `#0C831F` vs Red `#DC2626`). Label: `%`, `Orders`, `Late Orders`. | `status = 'delivered'`; Global `City` filter | **Morning (07–10): 92.19%** (`3,509` orders, `274` late); **Midday (11–14): 92.62%** (`3,253`, `240` late); **Afternoon (15–18): 92.83%** (`3,739`, `268` late); **Evening (19–21): 70.26%** (`7,387`, `2,197` late — **red**); **Night (22–23): 92.89%** (`1,884`, `134` late). |
| 4 | **Compliance by Cluster** | Which dark-store clusters miss target and contribute the most excess late orders? | Sorted Horizontal Bar Chart with 90% Reference Line | `SLA Compliance %` (continuous, axis 0%–100%) | `Cluster` (sorted ascending by `SLA Compliance %` / descending by `Excess Late Orders`) | Bar mark. Colour: **Green** (`#0C831F`) if `>= 90.0%`, **Red** (`#DC2626`) if `< 90.0%`. Label: `SLA %`, `Excess Late Orders`, `Avg Dist (km)`. Tooltip includes `Late GMV (INR)`. | `status = 'delivered'`; Global `City` filter; **Top-N filter** driven by `Top-N Clusters` parameter (default `5`, ranked by `Excess Late Orders` desc) | All 8 clusters (all red `< 90%`): **Whitefield 74.46%** (`+242.85` excess, `1.65 km`), **Lower Parel 83.43%** (`+21.03`), **Andheri West 83.62%** (`+15.74`), **Powai 83.66%** (`+14.69`), **Bandra 83.72%** (`+13.43`), **Koramangala 88.31%** (`−100.36`), **Indiranagar 88.50%** (`−101.71`), **HSR Layout 88.53%** (`−105.68`). Default Top-5 shows Whitefield through Bandra. |
| 5 | **Compliance by Category** | Which product categories miss target — and is the weakness real across cities/hours? | Horizontal Bar Chart with 90% Reference Line *(plus optional City breakdown on tooltip/colour)* | `SLA Compliance %` (continuous, axis 65%–95%) | `Category` (sorted ascending by `SLA Compliance %`) | Bar mark. Colour: `City` (`Mumbai` `#1D4ED8` vs `Bengaluru` `#D97706`) when `All Cities` selected so Mumbai F&V jumps out, or target status (`Red < 90%` / `Green >= 90%`) in single-city view. Label: `SLA %`, `Late Orders`. | `status = 'delivered'`; Global `City` filter; optional `Day-Part` cross-filter via dashboard action | Overall: **Fruits & Vegetables 80.07%** (`772` late; MUM **74.34%**, BLR **85.99%**), **Ice Cream & Frozen 83.07%** (`404` late; off-peak **93.67%**), **Personal Care & Household 84.82%** (`285`), **Grocery & Staples 85.56%** (`784`), **Dairy & Bakery 85.95%** (`409`), **Snacks & Beverages 86.06%** (`459`). |

- `Is On Time`: `IF [delivery_minutes] <= 10 THEN 1 ELSE 0 END`
- `Is Late`: `IF [delivery_minutes] > 10 THEN 1 ELSE 0 END`
- `SLA Compliance %`: `SUM([Is On Time]) / COUNT([order_id])` *(filtered to `status = 'delivered'`)*
- `Target Status`: `IF [SLA Compliance %] >= 0.90 THEN "At/Above Target" ELSE "Below Target" END`
- `Excess Late Orders`: `SUM([Is Late]) - COUNT([order_id]) * ATTR({FIXED : SUM([Is Late]) / COUNT([order_id])})` *(network late rate = `15.74%`; swap `FIXED` scope to `City` if the director wants within-city excess)*
- `Day-Part`: `IF DATEPART('hour',[order_ts]) <= 10 THEN 'Morning (07-10)' ELSEIF DATEPART('hour',[order_ts]) <= 14 THEN 'Midday (11-14)' ELSEIF DATEPART('hour',[order_ts]) <= 18 THEN 'Afternoon (15-18)' ELSEIF DATEPART('hour',[order_ts]) <= 21 THEN 'Evening (19-21)' ELSE 'Night (22-23)' END`

## C2. Interactivity Specification (3 marks)

### 1. Global Filter — `City`
- **Control type:** Single-value dropdown list (`(All)`, `Bengaluru`, `Mumbai`), default `(All)`.
- **Scope:** **Apply to Worksheets → All Using This Data Source** (Worksheets 1, 2, 3, 4, and 5 update synchronously; note: `Excess Late Orders` baseline stays anchored via `{FIXED}` so numbers remain comparable to the network 15.74% late rate, clearly noted in the tooltip).
- **Companion action filter:** Clicking a `Day-Part` bar (Worksheet 3) cross-filters Worksheets 1, 4, and 5 so heads can immediately test whether `Ice Cream & Frozen` recovers outside `Evening (19-21)` (`83.07%` → `93.67%`).

### 2. Parameter — `Top-N Clusters`
- **Name:** `Top-N Clusters`
- **Data type:** Integer
- **Allowable values:** Range — Minimum `3`, Maximum `8`, Step size `1`
- **Current (default) value:** `5`
- **Binding:** Applied as a Top-N filter on the `Cluster` pill in **Worksheet 4 (Compliance by Cluster)**: `By field → Top [Top-N Clusters] by [Excess Late Orders] (Sum/Calc, Descending)`. Default `5` displays `Whitefield` (`+242.85`), `Lower Parel` (`+21.03`), `Andheri West` (`+15.74`), `Powai` (`+14.69`), and `Bandra` (`+13.43`), keeping the worst five clusters visible without cluttering the canvas while letting ops heads expand to all `8` or focus on the top `3`.

### 3. Three Annotations (Mark, Point, Area)

| Type | Worksheet & Target | Exact Verbatim Annotation Text | Exact Values Referenced |
|---|---|---|---|
| **Mark Annotation** | **Worksheet 4 — Compliance by Cluster**, attached directly to the **`Whitefield`** bar | `"Whitefield outlier: 74.46% compliance (633 late, +242.85 excess late orders). Avg distance is 1.65 km vs 0.92 km at every other cluster — 14.0 pp below rest of Bengaluru (88.44%)."` | `74.46%`, `633` late, `+242.85` excess late orders, `1.65 km` vs `0.92 km`, `88.44%` rest of BLR |
| **Point Annotation** | **Worksheet 2 — Compliance by Week**, anchored at `(Week 4, 80.68%)` on the **Mumbai** line *(with note on both cities)* | `"Week 4 trough: Mumbai hit 80.68% (−5.50 pp vs Week 1's 86.18%) and Bengaluru fell to 81.86% (−4.97 pp vs 86.83%). Decline is entirely inside Evening 19–21."` | Mumbai W4 `80.68%` / W1 `86.18%` (`−5.50 pp`); Bengaluru W4 `81.86%` / W1 `86.83%` (`−4.97 pp`) |
| **Area Annotation** | **Worksheet 3 — Compliance by Day-Part**, shaded subtle light-red band behind the **`Evening (19–21)`** column *(or bar box spanning `70.26%` vs `90%` target)* | `"Evening crunch zone (19:00–21:59): 7,387 orders (37.4% of volume) produce 2,197 late orders — 70.6% of all misses (+1,033.95 excess). All other hours beat 90% (92.19%–92.89%)."` | `7,387` orders (`37.36%`), `2,197` late (`70.58%` of `3,113`), `+1,033.95` excess, off-peak range `92.19%–92.89%` |

## C3. Canvas Layout (`1200 × 768`) & Refresh Strategy (2 marks)

### Placement Order on a `1200 × 768` Fixed Canvas

| Order | Zone (`x, y, w × h` px) | Component | One-Line Reason for Placement |
|---:|---|---|---|
| 1 | Header strip (`0, 0, 1200 × 56`) | Title Banner ("Blinkit Regional 10-Min SLA Control Tower"), Subtitle (`2–29 Nov 2026 · INR · Synthetic`), Last Refresh Timestamp | Anchors scope, period, currency, and data freshness before any metric is read. |
| 2 | Top-left (`16, 68, 280 × 120`) | **Worksheet 1: SLA Compliance Big Number (BAN)** | Delivers the single go/no-go verdict (**84.26% vs 90.0% target**) at the top-left F-pattern entry point. |
| 3 | Top-center/right (`308, 68, 620 × 120`) | Compact Context KPI Strip (`Mumbai 83.60%`, `Bengaluru 84.92%`, `Late GMV: INR 12,39,490`, `Cancelled: 3.23%`) | Separates city-level accountability and tracks cancellations without contaminating the SLA denominator. |
| 4 | Top-right (`940, 68, 244 × 120`) | **Global Filter & Parameter Box** (`City` dropdown + `Top-N Clusters` slider, default `5`) | Keeps all global controls grouped beside the KPI header so heads can slice before reading charts. |
| 5 | Middle-left (`16, 204, 580 × 268`) | **Worksheet 2: Compliance by Week** (with Week 4 point annotation) | Shows the urgent trend ("why now?") immediately under the headline gap before breaking down causes. |
| 6 | Middle-right (`608, 204, 576 × 268`) | **Worksheet 3: Compliance by Day-Part** (with Evening area annotation) | Surfaces the #1 root cause (**Evening 19–21: 70.26%**) directly opposite the trend so the eye connects trend to peak. |
| 7 | Bottom-left (`16, 486, 580 × 266`) | **Worksheet 4: Compliance by Cluster** (Top-N, green/red, Whitefield mark annotation) | Moves from *when* to *where* — pinpoints the #2 structural bottleneck (**Whitefield 74.46%**). |
| 8 | Bottom-right (`608, 486, 576 × 266`) | **Worksheet 5: Compliance by Category** (with Mumbai F&V highlighted + cross-filter from Day-Part) | Completes *what* — isolates #3 (**Mumbai F&V 74.34%**) and lets heads verify Ice Cream's confounding via click-filter. |

### Recommended Refresh Frequency & Cost Rationale
- **Recommended refresh:** **Daily batch extract at 06:00 IST** (covering previous day 07:00–23:59 orders, with **Monday 06:00 IST** locking the prior week for the Director's weekly review).
- **Why NOT real-time (cost rationale):** This dashboard supports **tactical/weekly decisions**—adjusting evening shift rosters, auditing Mumbai produce prep workflows, and planning a Whitefield micro-hub—none of which change minute-by-minute. Running a live-connected real-time streaming pipeline on Tableau would require continuous CDC ingestion, an always-on hot compute warehouse, and high-frequency dashboard query credits, multiplying cloud/BI compute costs (often **5×–10×** a scheduled daily extract, roughly **INR 1.5–4.0 lakh/month** higher at multi-city scale) with **zero incremental decision value**—whereas operational live-dispatch alerts belong inside the store dispatch app, not on a regional executive BI board.
