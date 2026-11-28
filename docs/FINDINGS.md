# What the data says

Individual-market medical plans on HealthCare.gov, age 40, before tax credits, unless noted. "Both years" means the 29 states in both files (342 rating areas). Nothing is weighted by enrollment. The numbers come from the notebooks, and the gold tables behind them were recomputed independently from the CSVs.

## Prices rose almost everywhere

![Benchmark change by state](../charts/benchmark_change_by_state.png)

- The benchmark (second-lowest silver) premium rose in **28 of 29 states**. The median state rose **10%**, from +30% in Montana to −2% in Arkansas.
- Plans that kept their ID rose a median of **14%**. One in ten rose more than 26%, and 3.4% fell.
- 2027 benchmark premiums run from **$472** a month in New Hampshire to **$1,300** in Alaska.

## People are paying more for less

![Paying more for less](../charts/paying_more_for_less.png)

- **85%** of same-ID plans raised both the premium and the out-of-pocket max.
- The highest out-of-pocket max on any plan went from **$10,600** to **$12,000**.
- The silver plans meant for the lowest incomes (CSR 94) went from a median out-of-pocket max of **$1,750** to **$2,950**.

## There is less competition

![Issuers per area](../charts/issuers_per_area.png)

- Areas with a single issuer went from **1 to 6**: three in North Carolina, two in West Virginia, one in Indiana. All six had two issuers in 2026.
- **27** brand names no longer appear in a state where they sold in 2026, and **5** are new. Cigna went from 7 states to none, Molina from 6 to 1, CareSource from 4 to 1.
- A brand name that is gone isn't always a company that left. For example, the crosswalk sends all 26 of Paramount's linked Ohio plans to MedMutual. That could be an exit or two related companies combining, and ownership isn't in this data. Notebook 06 lists where each brand's plans go.
- One brand holds both of the two cheapest silver plans in **76%** of areas, so one company often sets the benchmark alone.

## Gold is cheaper than silver in a quarter of the country's areas here

![Gold below silver](../charts/gold_below_silver_by_state.png)

- The cheapest gold plan costs less than the cheapest silver in **95 of 342** areas (28%), down from 105 in 2026.
- It is true in every area of Texas, Missouri, Arkansas, West Virginia, Wyoming, Montana and Alaska, and in Delaware's one area.

## PPOs are disappearing

![Areas without a PPO](../charts/areas_without_ppo.png)

- PPOs fell from **424 to 289** plans (10.6% to 7.8%).
- Areas with no PPO went from **126 to 177** of 342. South Carolina alone is 46 of the 51 added.

## Other patterns

- **Age:** the median silver premium at 64 is 3.0 times the price at 21.
- **Tobacco:** the median state's surcharge grows from 6% at 21 to 15% at 64.
- **Unevenness:** in Florida the priciest rating area costs 2.4 times the cheapest.

## How sure to be

| Claim | Confidence | Why |
|---|---|---|
| Benchmark, issuer counts, gold below silver, PPO counts, same-plan change | High | Matched a separate calculation from the raw files |
| More issuers go with lower prices | Low | An association. Areas with 1 issuer sit 18% above their state average, but there are only six of them |
| 27 brands left a state | Medium | The names are gone, but some may have merged into a related company |
| Losing issuers caused increases | Not supported | Rank correlation across 29 states is +0.11 |
| Which metal level is cheapest for a given amount of care | Low | **Not robust.** Gold overtakes bronze at $9,000 of bills in one version of the model and $5,000 in the other. Bronze is cheapest again above $32,000 in one and never in the other |
| PPOs cost far more than HMOs | Depends on the state | The median state gap is +31%, but it runs from −10% (Wisconsin) to +198% (Florida) |
| Brand comparisons | Medium | Brands are grouped by name, and "Blue-branded" is many separate companies |

The data shows **what** changed and not **why**. Nothing here says whether policy, costs or exits drove the increases.
