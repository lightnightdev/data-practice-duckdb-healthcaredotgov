"""Shared helpers for the analysis notebooks: a read-only connection, queries as DataFrames, and a few chart types.

Charts given save="name" are also written to charts/name.png.
"""
from pathlib import Path

import duckdb
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns
from IPython.display import Markdown, display

ROOT = next(p for p in (Path("."), Path("..")) if (p / "data" / "warehouse.duckdb").exists())
CHARTS = ROOT / "charts"

# in-memory connection with the warehouse attached read-only, so analysis can't change it
con = duckdb.connect()
con.execute(f"ATTACH '{(ROOT / 'data' / 'warehouse.duckdb').as_posix()}' AS wh (READ_ONLY)")

# the two filters most questions need
MED = "market = 'Individual' AND NOT is_dental AND is_on_exchange"          # individual medical plans on the exchange
BOTH = "state_code IN (SELECT state_code FROM wh.gold.yoy_benchmark)"       # the 29 states in both years
METALS = ["Catastrophic", "Bronze", "Expanded Bronze", "Silver", "Gold", "Platinum"]

# colors checked for color-blind separation; light to dark blue always means 2026 to 2027
BLUE, ORANGE, AQUA, GRAY = "#257de0", "#f47230", "#00b894", "#c2c2c2"
Y26, Y27 = "#84b9f3", "#2370cd"
INK, MUTED = "#191919", "#666666"
RAMP = sns.blend_palette(["#f4f8fe", "#cce3fd", "#84b9f3", "#257de0", "#0e3d7e"], as_cmap=True)

pd.set_option("display.max_colwidth", 80)
sns.set_theme(style="white", rc={
    "figure.dpi": 110, "font.sans-serif": ["Segoe UI", "DejaVu Sans"], "font.size": 10,
    "axes.edgecolor": GRAY, "axes.labelcolor": MUTED, "text.color": INK, "xtick.color": MUTED, "ytick.color": MUTED,
    "axes.spines.top": False, "axes.spines.right": False, "axes.titlelocation": "left",
    "grid.color": "#e7e7e7", "grid.linewidth": 0.8, "legend.frameon": False,
})


def q(sql, **params):
    """Run a query and return a DataFrame. Tables are named wh.schema.table. Use $name for parameters."""
    return con.execute(sql, params or None).df()


def say(text):
    """Show a takeaway. Its numbers come from the query above it, so they stay right after a rebuild."""
    display(Markdown(text.replace("$", "\\$")))  # escaped so two dollar amounts aren't read as math


def start_ui():
    """Open DuckDB UI in the browser on this same connection."""
    con.execute("CALL start_ui()")


# number formats for axes and text
def usd(v, _=None):
    return f"${v:,.0f}"


def pct(v, _=None):
    return f"{100 * v:.0f}%"


def signed(v, _=None):
    return f"{100 * v:+.0f}%"


def finish(ax, title, subtitle="", xlabel="", ylabel="", grid="y", xfmt=None, yfmt=None, save=None):
    """Titles, labels and light gridlines, then show the chart (and save it if asked)."""
    ax.set_title(title, fontsize=13, fontweight="bold", pad=24 if subtitle else 8)
    if subtitle:
        ax.annotate(subtitle, (0, 1), xycoords="axes fraction", xytext=(0, 8), textcoords="offset points", fontsize=9.5, color=MUTED)
    ax.set(xlabel=xlabel, ylabel=ylabel)
    if xfmt:
        ax.xaxis.set_major_formatter(xfmt)
    if yfmt:
        ax.yaxis.set_major_formatter(yfmt)
    ax.set_axisbelow(True)
    ax.grid(False)
    if grid:
        ax.grid(True, axis=grid)
    plt.tight_layout()
    if save:
        CHARTS.mkdir(exist_ok=True)
        plt.savefig(CHARTS / f"{save}.png", dpi=160, bbox_inches="tight", facecolor="white")
    plt.show()


def dumbbell(df, title, subtitle="", labels=None, xlim=None, **kw):
    """2026 and 2027 as two joined dots per row. df has columns 2026 and 2027, top row first."""
    df = df[::-1]
    fig, ax = plt.subplots(figsize=(8, 0.27 * len(df) + 1.6))
    ax.hlines(df.index, df[2026], df[2027], color=GRAY, linewidth=2, zorder=1)
    ax.plot(df[2026], df.index, "o", color=Y26, markersize=8, label="2026", zorder=2)
    ax.plot(df[2027], df.index, "o", color=Y27, markersize=8, label="2027", zorder=2)
    if labels is not None:
        for name, (a, b) in df[[2026, 2027]].iterrows():
            ax.annotate(labels[name], (max(a, b), name), xytext=(8, 0), textcoords="offset points", va="center", fontsize=8.5, color=MUTED)
    if xlim:
        ax.set_xlim(*xlim)
    ax.legend(loc="center left", bbox_to_anchor=(1.01, 0.5))
    finish(ax, title, subtitle, grid="x", **kw)


def pairs(df, title, subtitle="", horizontal=False, **kw):
    """2026 and 2027 as side-by-side bars per row. df has columns 2026 and 2027."""
    fig, ax = plt.subplots(figsize=(8, 0.55 * len(df) + 1.4 if horizontal else 4))
    x = range(len(df))
    for shift, year, color in ((-0.2, 2026, Y26), (0.2, 2027, Y27)):
        bar = ax.barh if horizontal else ax.bar
        bar([i + shift for i in x], df[year], 0.36, color=color, label=str(year))
    (ax.set_yticks if horizontal else ax.set_xticks)(list(x), [str(i) for i in df.index])
    if horizontal:
        ax.invert_yaxis()
    ax.legend(loc="center left", bbox_to_anchor=(1.01, 0.5))
    finish(ax, title, subtitle, grid="x" if horizontal else "y", **kw)


# (column, row) of each state in a tile map, where every state is one equal square
TILES = {s: (int(c), int(r)) for s, c, r in (t.split(",") for t in """AK,0,0 ME,11,0 VT,10,1 NH,11,1 WA,1,2 ID,2,2 MT,3,2 ND,4,2
MN,5,2 IL,6,2 WI,7,2 MI,8,2 NY,9,2 RI,10,2 MA,11,2 OR,1,3 NV,2,3 WY,3,3 SD,4,3 IA,5,3 IN,6,3 OH,7,3 PA,8,3 NJ,9,3 CT,10,3 CA,1,4 UT,2,4
CO,3,4 NE,4,4 MO,5,4 KY,6,4 WV,7,4 VA,8,4 MD,9,4 DE,10,4 AZ,2,5 NM,3,5 KS,4,5 AR,5,5 TN,6,5 NC,7,5 SC,8,5 DC,9,5 OK,4,6 LA,5,6 MS,6,6
AL,7,6 GA,8,6 HI,0,7 TX,4,7 FL,9,7""".split())}


def tilemap(values, title, subtitle="", fmt=usd, save=None):
    """US tile map of a Series indexed by state code. States without a value are gray."""
    norm = plt.Normalize(min(values.min(), 0) if values.min() < 0 else values.min() * 0.8, values.max())
    fig, ax = plt.subplots(figsize=(9, 6))
    for s, (c, r) in TILES.items():
        has = s in values.index
        shade = norm(values[s]) if has else 0
        ax.add_patch(plt.Rectangle((c, -r), 0.94, 0.94, color=RAMP(shade) if has else "#f1f1f1"))
        ink = "white" if shade > 0.55 else INK if has else "#a8a8a8"
        ax.text(c + 0.47, -r + (0.6 if has else 0.47), s, ha="center", va="center", fontsize=10, fontweight="bold" if has else "normal", color=ink)
        if has:
            ax.text(c + 0.47, -r + 0.28, fmt(values[s]), ha="center", va="center", fontsize=8.5, color=ink)
    ax.set(xlim=(0, 12), ylim=(-7.1, 1.1), aspect="equal", xticks=[], yticks=[])
    sns.despine(ax=ax, left=True, bottom=True)
    finish(ax, title, subtitle, grid=None, save=save)
