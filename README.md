# Marketplace data warehouse, 2026 and 2027

A DuckDB warehouse built from the public files CMS releases for HealthCare.gov plans. It loads every premium and plan for two years (4.35 million prices, 9,885 plans), cleans them, and answers questions about cost, competition and coverage.

![Change in benchmark premium by state](charts/benchmark_change_map.png)

## Start here

| If you want to | Read |
|---|---|
| See what the data says | [docs/FINDINGS.md](docs/FINDINGS.md) |
| Understand each transformation | [docs/WAREHOUSE.md](docs/WAREHOUSE.md) |
| Know what each notebook does | [docs/NOTEBOOKS.md](docs/NOTEBOOKS.md) |
| Learn data engineering from this project | [docs/LEARN_DATA_ENGINEERING.md](docs/LEARN_DATA_ENGINEERING.md) |
| Find more data to add | [data/DOWNLOADS.md](data/DOWNLOADS.md) |

## How it fits together

```mermaid
flowchart LR
    csv["CSV files<br/>data/raw"] --> bronze["bronze<br/>exact copies, all text"]
    bronze --> silver["silver<br/>typed, one row per thing"]
    silver --> checks{"22 data checks"}
    checks -- any fail --> stop["stop, gold is not rebuilt"]
    checks -- all pass --> gold["gold<br/>tables that answer questions"]
    gold --> nb["11 analysis notebooks"]
    nb --> png["charts/*.png"]
```

## Folders

| Folder | What is in it |
|---|---|
| `data/raw/2026`, `data/raw/2027` | The CMS files. Never edited. |
| `data/warehouse.duckdb` | The warehouse. Safe to delete, because the build notebook recreates it. |
| `data/sandbox_2027.duckdb` | An earlier experiment (was `test.duckdb`). Nothing here uses it. |
| `notebooks/` | `00` builds the warehouse, `01` to `11` analyze it, `mkt.py` holds shared helpers. |
| `charts/` | 22 PNGs, rewritten each time the notebooks run. |
| `scripts/audit.py` | Recomputes every gold table from the CSVs a second way and compares. |
| `docs/` | The guides above. |

## Run it

1. Open `notebooks/00_build_warehouse.ipynb` with the `.venv` kernel and run all. It takes about 20 seconds.
2. Run any notebook from `01` to `11`.
3. To check the results, run `.venv\Scripts\python.exe scripts\audit.py`. It should end with `ALL MATCH`.

Shut down the other notebooks, and DuckDB UI, before rebuilding. An open reader blocks the rebuild.

To set up a new environment: `uv pip install duckdb ipykernel pandas matplotlib seaborn`

**DuckDB UI:** it has no documented way to open `.ipynb` files. Instead, uncomment `start_ui()` in the first cell of any analysis notebook. That opens the UI on the same read-only connection, and you can paste in any query that has no `{...}` or `$name` in it.

## What this data can't tell you

- **No enrollment counts.** Medians are across plans, areas or states, so a plan nobody buys counts as much as a popular one.
- **No service areas.** A plan priced in a rating area may not be sold in every county there. The benchmark and competition figures are approximate for that reason.
- **Not every state.** These files cover states that use HealthCare.gov: 30 in 2026 and 29 in 2027 (Oregon is missing from 2027). Comparisons use the 29 in both.
- **Prices before tax credits.** Most buyers pay less than these premiums.
