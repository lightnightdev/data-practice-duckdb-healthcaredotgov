# Learn data engineering with this project

Data engineering is the work between "someone published a file" and "someone can trust the answer." This guide teaches the main ideas using a real warehouse, including the mistakes made while building it.

**Before you start:** you need basic SQL (`SELECT`, `JOIN`, `GROUP BY`). Run `notebooks/00_build_warehouse.ipynb` once. Then open a terminal in the project folder and type:

```
duckdb -readonly data/warehouse.duckdb
```

Read-only means you can't break anything. Paste in each example as you reach it.

**A little background on the data.** Every health plan on HealthCare.gov files a price for each age, in each *rating area* (a group of counties). Plans come in *metal levels*: bronze has low premiums and high deductibles, and platinum is the reverse. An *issuer* is an insurance company.

---

## 1. Why layers?

You could write one giant query from CSV to answer. When it gave a strange number, you couldn't tell whether the file, the cleaning or the math was wrong. Layers let you check each part on its own.

| Layer | Its one job | Rule | Here |
|---|---|---|---|
| **Bronze** | Keep what arrived | Never change values | `bronze.rates` |
| **Silver** | Make it correct | One row per real thing, right types | `silver.fct_rate` |
| **Gold** | Make it useful | Shaped around a question | `gold.benchmark_silver` |

A good test: **if someone says a number is wrong, can you walk backwards to the original row?** Here you can, because bronze is never edited.

## 2. Load first, clean later

Bronze keeps every column as text. That looks lazy, but it protects you. If a loader guesses that a column is a number and one row says `Not Applicable`, the load either fails or quietly loses that value.

Text can't be used for math, though. Compare the largest deductible as text and as a number:

```sql
SELECT max(TEHBDedInnTier1Individual) AS as_text,
       max(silver.money(TEHBDedInnTier1Individual)) AS as_number
FROM bronze.plan_attributes;
```

Text sorts character by character, so `$975` comes after `$12,000`. **Store text in bronze, and convert in silver.**

This order (load, then transform inside the database) is called **ELT**. The older style, **ETL**, transforms before loading. ELT lets you fix a cleaning mistake without getting the files again.

## 3. Write each rule once

Money arrives in several shapes: `$7,000`, `$7000 per person`, `Not Applicable`. The rule for reading it lives in one function:

```sql
SELECT silver.money('$7,000') AS a, silver.money('$7000 per person') AS b, silver.money('Not Applicable') AS c;
```

If that rule were pasted into 30 columns and turned out wrong, you'd have 30 places to fix and would miss one.

## 4. Grain: the most important idea here

The **grain** of a table is what one row means. Say it in a sentence before you write any SQL:

> One row of `fct_rate` is one price, for one plan, in one area, at one age, for one tobacco category, from one start date, in one plan year.

Then **prove it**. If the grain is right, counting rows and counting distinct keys gives the same number:

```sql
SELECT count(*) AS row_count,
       count(DISTINCT (plan_year, plan_id, rating_area_id, age_label, tobacco_preference, rate_effective_date)) AS distinct_keys
FROM silver.fct_rate;
```

## 5. Fan-out: the bug that doesn't look like a bug

Each plan has up to seven variants. Join prices to variants instead of plans, and every price repeats:

```sql
SELECT 'joined to plans' AS version, count(*) AS row_count
FROM silver.fct_rate JOIN silver.dim_plan USING (plan_year, plan_id)
UNION ALL
SELECT 'joined to variants', count(*)
FROM silver.fct_rate JOIN silver.dim_plan_variant USING (plan_year, plan_id)
UNION ALL
SELECT 'forgot plan_year', count(*)
FROM silver.fct_rate JOIN silver.dim_plan USING (plan_id);
```

| Version | Rows |
|---|---|
| joined to plans | 4,351,570 (correct) |
| joined to variants | 14,847,632 |
| forgot `plan_year` | 7,778,357 |

No error appears in any of them. Averages still look reasonable. **Count rows before and after every join.**

## 6. Facts and dimensions

| | Fact table | Dimension table |
|---|---|---|
| Holds | Measurements, such as prices | Descriptions, such as plan names |
| Size | Many rows | Few rows |
| Here | `fct_rate` (4.35 million) | `dim_plan` (9,885), `dim_issuer` (684) |

A fact table surrounded by dimensions is a **star schema**. A plan's name is stored once per year, not repeated on hundreds of price rows.

## 7. Keys, and how they break over time

With one year of data, `plan_id` identified a plan. Adding a second year broke that: 3,756 plan IDs appear in both. The key became `(plan_year, plan_id)`, and every join had to change. **Ask early what would stop a key from being unique later: another year, another country, another source?**

## 8. Values that lie

Some prices are `9999` or `0`. Those are codes that mean "not sold", and a code that looks like data is called a **sentinel value**. Look at what they do to an average:

```sql
SELECT round(avg(individual_rate_raw), 2) AS with_sentinels,
       round(avg(individual_rate), 2) AS without
FROM silver.fct_rate JOIN silver.dim_plan p USING (plan_year, plan_id)
WHERE plan_year = 2027 AND p.is_dental AND p.market = 'Individual' AND age_label = '40';
```

The average dental price goes from **$37.50** to **$27.26**. The fix has three parts worth copying:

1. **Don't delete the row.** Set the usable value to NULL.
2. **Keep the original** in `individual_rate_raw`.
3. **Say why** in `rate_status`, so anyone can review the decision.

A harder case: one dental plan listed adult prices over $1,000 a month. That isn't an obvious code like 9999. It only showed up by looking at the spread of values and asking whether they made sense. **Look at the minimum, the maximum and the shape of every important column.**

## 9. NULL is not zero

`NULL` means "unknown" or "doesn't apply". It spreads through math (`NULL + 5` is NULL), and averages skip it. Ask what a missing value means each time:

- A plan with no tobacco price charges everyone the same, so its **surcharge** is 0. The code fills in 0 on purpose.
- A plan with no drug deductible column isn't a plan with a $0 drug deductible. That stays NULL.

## 10. Idempotent builds

**Idempotent** means running it twice gives the same result as running it once. Every table here uses `CREATE OR REPLACE`, so a half-finished run is fixed by running it again. That isn't enough by itself: an earlier version of `area_competition` named the largest brand with `arg_max`, which picks any one of several tied brands. The same input gave different names on different runs. The fix was to say how ties are broken: `first(issuer_name ORDER BY plans DESC, issuer_name)`. If the build used `INSERT` instead, a second run would double the data.

## 11. Tests that stop the line

A check is a query that counts problems. Zero means pass:

```sql
SELECT count(*) AS prices_without_a_plan
FROM silver.fct_rate f ANTI JOIN silver.dim_plan p USING (plan_year, plan_id);
```

Two things make checks useful:

- **They run before gold**, so a problem can't reach the answers.
- **They stop the build.** A warning that nobody reads is not a check.

**A true story.** When the 2026 data was added, the check "a tobacco price is never below the standard price" failed on 84 rows. The tempting fix was to delete the check. Looking first showed that all 84 belonged to one insurer and were off by exactly one cent: rounding. The check now allows one cent and still catches anything larger. **When a test fails, find out why before you change the test.**

And test your tests. Break the data on purpose and confirm they fail. A check that can't fail proves nothing.

## 12. Matching things across sources and time

**Same company, several IDs.** Counting issuer IDs overstated competition in 8 areas in 2027, because one brand can hold more than one ID in a state. A clue gave it away: a Texas brand seemed to sell in 32 areas, and Texas has 27. **Impossible numbers are gifts. Chase them.**

**Same plan, new year.** CMS publishes a *crosswalk* that links old plans to new ones. But some links go to a different insurer's plan. Calling that "the plan's price change" would be wrong, so each link is labeled:

```sql
SELECT link_type, count(DISTINCT plan26) AS plans, round(100 * median(pct_change), 1) AS median_pct_change
FROM gold.yoy_plan GROUP BY 1 ORDER BY 2 DESC;
```

**A label that contradicted its own columns.** The first version of `link_type` had a bug. It called a link `different issuer` when the issuer **ID** changed, but the columns beside it held brand **names**. Someone reading this project asked why this query returned rows:

```sql
SELECT issuer_2026, issuer_2027, count(*) AS link_ct
FROM gold.yoy_plan
WHERE link_type = 'different issuer' AND issuer_2026 = issuer_2027
GROUP BY issuer_2026, issuer_2027;
```

It returned 360 plan-area rows from three brands that had retired an issuer ID and moved their plans to another one. Now it returns none. Those 42 plans have their own label, `same brand, new issuer ID`, because their prices moved differently:

```sql
SELECT link_type, count(*) AS plans, round(100 * median(change), 1) AS median_pct_change
FROM (SELECT plan26, any_value(link_type) AS link_type, median(pct_change) AS change FROM gold.yoy_plan GROUP BY plan26)
GROUP BY 1 ORDER BY 2 DESC;
```

Three lessons:

- **Define the word before you code it.** "Issuer" meant an ID in one column and a brand in another.
- **Ask for rows that shouldn't exist.** "Show me where the label and the data disagree" finds bugs that totals hide. It's now a check in the build.
- **Fixing the label doesn't settle the question.** Two different names can still be one company.

## 13. Summaries can mislead too

Correct data can still give a misleading answer. Florida has 67 rating areas and South Carolina has 46, out of 342. Any figure pooled across areas is mostly about them:

```sql
SELECT round(100 * median(pct_change), 1) AS pooled_across_areas,
       (SELECT round(100 * median(m), 1) FROM (SELECT median(pct_change) AS m FROM gold.yoy_benchmark GROUP BY state_code)) AS typical_state
FROM gold.yoy_benchmark;
```

Neither is wrong. They answer different questions: "a typical area" and "a typical state". **Say which one you mean.**

This project nearly reported that PPOs cost 120% more than HMOs. That was Florida (+198%). Other states ran from −10% to +66%.

## 14. Check it a second way

[`scripts/audit.py`](../scripts/audit.py) recomputes every gold table from the CSVs in pandas, without using any of the warehouse's SQL, and compares. If two different methods agree, a mistake would have to be made twice. If they disagree, you've learned something.

It has limits. **An audit only covers the columns it compares.** This one checked the price changes in `yoy_plan` and passed while `link_type`, two columns away, was wrong. It now compares the labels too. And if both versions share a wrong **assumption**, both will be wrong together. So the project also tests assumptions, which is called **sensitivity analysis**. Notebook 04 compares metal levels with a simple cost model, then again leaving out plans the model can't describe well. The answer changed a lot, so the finding is marked as not robust. **A result that depends on an arbitrary choice isn't a result yet.**

---

## How a good transformation should work

Use this as a checklist for your own work.

- [ ] I can say the grain in one sentence, and I tested it
- [ ] I counted rows before and after every join
- [ ] Types are converted once, in one place
- [ ] Nothing is deleted silently, and bad values are flagged with a reason
- [ ] I know what NULL means in each column I use
- [ ] Running it twice gives the same result
- [ ] Checks run before anyone sees the output, and stop the build
- [ ] I broke something on purpose and a check caught it
- [ ] Any number can be traced back to the original file
- [ ] I looked at the extremes and asked if they are possible
- [ ] Limits are written down next to the results

## Exercises

Try each one before opening the answer.

**1. Grain.** What is one row of `silver.dim_plan`? Write a query that proves it.

<details><summary>Answer</summary>

One plan in one year. If this returns 0, the grain holds:

```sql
SELECT count(*) - count(DISTINCT (plan_year, plan_id)) AS duplicates FROM silver.dim_plan;
```
</details>

**2. Spot the bug.** Someone reports the median 2027 silver premium at 40 with the query below. What's wrong?

```sql
SELECT median(individual_rate) AS premium FROM gold.v_rates WHERE metal_level = 'Silver' AND age_min = 40;
```

<details><summary>Answer</summary>

It blends 2026 with 2027, and it includes small-group plans and any that aren't sold on the exchange. Fixed:

```sql
SELECT median(individual_rate) AS premium FROM gold.v_rates
WHERE plan_year = 2027 AND market = 'Individual' AND NOT is_dental AND is_on_exchange
  AND metal_level = 'Silver' AND age_min = 40;
```
</details>

**3. Write a check.** Every plan's out-of-pocket max should be at least as large as its medical deductible. Write a query that counts medical plans that break this rule, in the same style as the checks in the build.

<details><summary>Answer</summary>

```sql
SELECT count(*) AS problems FROM silver.dim_plan
WHERE NOT is_dental AND moop_individual < deductible_medical_individual;
```

If it isn't 0, look at the rows before deciding whether the rule or the data is wrong.
</details>

**4. Build a gold table.** Design a table with the cheapest plan of each metal level in each area for 2027, including its name. State the grain first, then write the query.

<details><summary>Answer</summary>

Grain: one row per area and metal level.

```sql
SELECT state_code, rating_area_id, metal_level, plan_name, issuer_name, individual_rate
FROM gold.v_rates
WHERE plan_year = 2027 AND market = 'Individual' AND NOT is_dental AND is_on_exchange AND age_min = 40
QUALIFY row_number() OVER (PARTITION BY state_code, rating_area_id, metal_level ORDER BY individual_rate, plan_id) = 1;
```

Ordering by `plan_id` second matters. Without it, a tie could give a different plan each run, and the build wouldn't be idempotent.
</details>

**5. Think it through.** You're given 2025 files. Which tables and checks would need to change?

<details><summary>Answer</summary>

Bronze needs the new files in its two lists. Silver and most gold tables already carry `plan_year` and would just work. But `plan_link` and the `yoy_*` tables assume 2026 to 2027, and the check that counts exactly two plan years would fail. That failure is the check doing its job: it makes you decide what comparing three years should mean.
</details>

## Words to know

| Word | Meaning |
|---|---|
| Grain | What one row of a table represents |
| Fan-out | A join that repeats rows because the other side has several matches |
| Sentinel value | A fake value, such as 9999, that stands for "no data" |
| Idempotent | Running it again doesn't change the result |
| Fact, dimension | Tables of measurements, and tables that describe them |
| ELT | Load the raw data first, then transform it in the database |
| Lineage | The path from a result back to its source |
| Crosswalk | A table that links IDs in one system or year to another |
| Sensitivity analysis | Changing an assumption to see whether the answer changes |

## Where to go next

1. Read the build notebook with [WAREHOUSE.md](WAREHOUSE.md) beside it.
2. Add the service-area file (see [DOWNLOADS.md](../data/DOWNLOADS.md)) and work out which counties each plan really covers. What is the grain of that table?
3. Add your own check to the build, then break the data so that it fails.
4. Rebuild the project in **dbt**, a popular tool for this work. Layers become folders, checks become tests, and the diagram in the README is drawn for you.
