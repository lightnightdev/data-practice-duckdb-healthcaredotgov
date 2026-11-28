# The warehouse, step by step

Everything here happens in [`notebooks/00_build_warehouse.ipynb`](../notebooks/00_build_warehouse.ipynb), in this order. Every table is made with `CREATE OR REPLACE`, so running it again gives the same result.

## Step 1. Set up

Connects to `data/warehouse.duckdb`, creates the `bronze`, `silver` and `gold` schemas, and defines one function:

`silver.money(text)` turns `$7,000` and `$7000 per person` into `7000.00`. Text with no dollar amount, such as `Not Applicable`, becomes NULL.

## Step 2. Bronze: exact copies

| Table | Rows | One row is |
|---|---|---|
| `bronze.rates` | 4,351,570 | One price: a plan, rating area, age and start date |
| `bronze.plan_attributes` | 42,121 | One plan variant |

Both years are loaded into each table. Every column stays text, so nothing is lost or guessed at. `ingested_at` records when the row was loaded. Files are matched on column **names**, because 2027 added two columns that 2026 doesn't have.

## Step 3. Silver: clean, typed tables

Every yearly silver table has `plan_year`. **3,756 plan IDs appear in both years**, so always filter or join on it.

### `silver.dim_issuer` (684 rows)

One row per issuer ID and year, with its state and brand name. A brand can hold several issuer IDs in one state.

### `silver.dim_plan_variant` (42,121 rows)

One row per plan variant. The last two digits of the ID say which kind:

| Suffix | Variant |
|---|---|
| 00, 01 | Standard plan, off and on the exchange |
| 02, 03 | Zero and limited cost sharing |
| 04, 05, 06 | Silver with cost-sharing reductions (73%, 87% and 94%) |

Amounts are for one in-network person, first network tier. Which source column holds the deductible depends on the plan:

| Plan | Deductible comes from |
|---|---|
| Medical, one combined deductible | `TEHB…` columns |
| Medical, separate drug deductible | `MEHB…` (medical) and `DEHB…` (drug) |
| Dental | `MEHB…` |

### `silver.dim_plan` (9,885 rows)

One row per plan and year, using the standard variant (01 if there is one, otherwise 00). A check confirms the two never disagree on deductible, out-of-pocket max or HSA eligibility.

### `silver.fct_rate` (4,351,570 rows)

One row per price. Two changes matter:

- **Age** becomes `age_min`: `0-14` is 0, `64 and over` is 64, `Family Option` is NULL.
- **`rate_status`** marks rows that aren't prices. `individual_rate` is NULL for the zero and placeholder rows, and `individual_rate_raw` always keeps the original.

| `rate_status` | 2026 | 2027 | Why it isn't an ordinary price |
|---|---|---|---|
| `valid` | 2,158,640 | 2,041,948 | (it is one) |
| `zero` | 70,592 | 69,884 | Filed as $0, all dental, mostly child-only plans at adult ages |
| `placeholder_9999` | 3,256 | 704 | Filed as $9,999, dental |
| `placeholder_high` | 2,944 | 2,944 | One Michigan child-only dental plan at over $1,000 for adults. Real dental prices here are under $100 |
| `family_option` | 329 | 329 | A dental family price with no age. The price is kept, but age-based tables leave it out |

### `silver.plan_link` (3,611 rows)

Pairs a 2026 medical plan with its 2027 plan, using the CMS crosswalk. The crosswalk works by county, so one 2026 plan can point to several 2027 plans. The rule: link to the same ID if it continues in any county, otherwise link only when there is exactly one target. If the crosswalk file is missing, plans with the same ID in both years are linked instead.

It links 3,611 of the 3,985 on-exchange 2026 plans in the 29 shared states.

`link_type` says how alike the two plans are. The first rule that fits wins:

| `link_type` | Rule | Plans |
|---|---|---|
| `same plan` | The plan ID is unchanged | 2,815 |
| `same issuer, new plan` | The issuer ID (first 5 characters of the plan ID) is unchanged | 600 |
| `same brand, new issuer ID` | The brand name is unchanged, and the issuer ID isn't | 42 |
| `different issuer` | The brand name changed | 154 |

Both the ID and the name are needed, because an issuer can retire one ID and move its plans to another ID under the same brand. A different brand name isn't always a different company. Ownership isn't in this data.

## Step 4. Data checks

Twenty-two queries, each counting problems. All must return 0, or the notebook stops before gold is rebuilt.

| Kind | What is checked |
|---|---|
| Nothing lost | Row counts match bronze. Every plan reaches `dim_plan`. Both years are present |
| Keys | Every table's key is unique. Each 2026 plan has at most one link |
| Links | Both brand names are known for every link, and `different issuer` is used exactly when they differ |
| Relationships | Every price has a plan, every plan has prices, every plan has an issuer, and states and issuers agree |
| Parsing | Every `$` amount parses. Every medical plan has a deductible and an out-of-pocket max |
| Values | Valid prices are above 0, below 9,999, and have an age. Tobacco prices are never below standard prices by more than a cent |

The cent of tolerance is there because one Wisconsin issuer's 2026 file has 84 rows that are off by exactly $0.01.

## Step 5. Gold: tables that answer questions

`gold.v_rates` is a view of valid prices joined to plan and issuer. Most of the tables below start from it. Unless noted, they cover individual medical plans on the exchange.

| Table | Rows | One row is | Answers |
|---|---|---|---|
| `premium_by_area` | 19,824 | Year, area, metal level, plan type, age (21, 40, 64) | What does coverage cost here? |
| `benchmark_silver` | 691 | Year and area | What is the second-lowest silver price at 40? |
| `metal_prices` | 691 | Year and area | What is the cheapest bronze, silver and gold? Is gold below silver? |
| `area_competition` | 691 | Year and area | How many brands sell here, and how dominant is the largest? |
| `issuer_price_position` | 2,970 | Year, area, brand | Is this brand above or below the local median? |
| `plan_value` | 47,269 | Year, area, plan | Premium, deductible, out-of-pocket max and worst-case year |
| `csr_value` | 236 | Year, state, cost-sharing level | How much do cost-sharing reductions help? |
| `tobacco_surcharge` | 383 | Year, state, brand (plus state totals) | How much more do tobacco users pay? |
| `dental_pricing` | 299 | Year, state, market, level, age group | What does standalone dental cost? |
| `shop_quarterly` | 72 | Year, state, dental or medical, quarter | How do small-group prices move in a year? |
| `yoy_benchmark` | 342 | Area | How did the benchmark change? |
| `yoy_issuer` | 175 | State and brand | Who stayed, left or entered? |
| `yoy_plan` | 19,674 | Linked plan and area | How did this plan's price and cost sharing change? |

`yoy_plan.link_type` comes from `silver.plan_link` and says how comparable a pair is. Only `same plan` is like for like. The other three are where CMS moves people, and they aren't the same product.

## Choices you might make differently

| Choice | Why | Effect |
|---|---|---|
| Count issuers by brand name, not ID | Shoppers see brands, and some brands hold more than one ID in a state | Counts are lower in 8 of the 342 areas in 2027 |
| Age 40 as the reference | Individual medical prices follow a fixed age curve, so one age stands for all | Dollar amounts are for a 40-year-old |
| Benchmark uses the full premium | The essential-benefits share isn't applied | Slightly different from the official benchmark |
| First network tier only | Keeps one number per plan | 27% of individual medical plans in 2027 have a second tier |
| Dental prices of $300 or more are placeholders | Every other dental price is under $100 | Affects one plan per year |
