# The notebooks

Run `00` first. The others only read the warehouse, so you can run them in any order.

| Notebook | Question | Look for |
|---|---|---|
| [00_build_warehouse](../notebooks/00_build_warehouse.ipynb) | (builds everything) | The 22 checks, all `ok` |
| [01_overview](../notebooks/01_overview.ipynb) | What was loaded, and what was set aside? | `rate_status` counts |
| [02_premiums](../notebooks/02_premiums.ipynb) | What does coverage cost in 2027? | The state map, and the spread inside states |
| [03_competition](../notebooks/03_competition.ipynb) | Where is there real competition? | Single-issuer areas, and one brand holding both cheapest plans |
| [04_plan_value](../notebooks/04_plan_value.ipynb) | Which metal level is cheapest in the end? | Two takeaways that disagree. Read both |
| [05_silver_loading](../notebooks/05_silver_loading.ipynb) | Where does gold cost less than silver? | States where it is true everywhere |
| [06_compare_2026_2027](../notebooks/06_compare_2026_2027.ipynb) | What changed between years? | The change map, same-plan increases, issuer exits |
| [07_issuers](../notebooks/07_issuers.ipynb) | How do the brands compare? | Who left states, and who prices below the market |
| [08_tobacco_dental_shop](../notebooks/08_tobacco_dental_shop.ipynb) | How do the other prices work? | The tobacco heatmap |
| [09_plan_shopper](../notebooks/09_plan_shopper.ipynb) | Which plan is cheapest for how much care? | Change `state`, `area` and `age` at the top |
| [10_cost_sharing_squeeze](../notebooks/10_cost_sharing_squeeze.ipynb) | Are people paying more for less? | Share of plans that raised both premium and out-of-pocket max |
| [11_network_types](../notebooks/11_network_types.ipynb) | Where can you still buy a PPO? | Areas with none |

## How an analysis notebook is laid out

1. `from mkt import *` connects read-only and loads the helpers.
2. Each section is one question: a heading, a query, a chart, and a takeaway.
3. Takeaways are computed from the query result, so they stay correct when the data changes.

## The helpers in `mkt.py`

| Helper | What it does |
|---|---|
| `q(sql)` | Runs a query and returns a DataFrame. Tables are named `wh.schema.table` |
| `say(text)` | Shows a takeaway |
| `MED`, `BOTH` | The two filters most queries need: individual medical plans on the exchange, and states in both years |
| `dumbbell`, `pairs`, `tilemap` | Charts: joined dots, paired bars, and a US map of equal squares |
| `finish(ax, …, save="name")` | Adds titles and gridlines, and writes `charts/name.png` |
| `start_ui()` | Opens DuckDB UI on the same connection |

In every two-year chart, light blue is 2026 and dark blue is 2027.

## Add your own

```python
from mkt import *

d = q(f"""
SELECT state_code, median(individual_rate) AS premium
FROM wh.gold.v_rates
WHERE {MED} AND plan_year = 2027 AND age_min = 40 AND metal_level = 'Gold'
GROUP BY 1
""").set_index("state_code").premium
tilemap(d, "Median gold premium, 2027", "age 40, $ per month", save="my_gold_map")
```

Always filter on `plan_year`. Without it, both years are blended together.
