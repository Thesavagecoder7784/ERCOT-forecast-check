"""Step 3 (question 1): does the "80% sure" estimate hold 80% of the time?

    python 03_test_p80.py

For every hour, a "hit" is: what the fleet could have produced (`avail`) came
in at or above the day-ahead safe estimate (P80). If the estimate is honest the
hit rate is about 80%. Well below 80% means it promises too much; well above
means it is more cautious than it says.

Only hours where the safe estimate is at least 100 MW are counted. At night,
and at the very edges of daylight, the estimate and the output are both about
zero, and 0 >= 0 would count as a free "hit".

"Could have produced" is measured three ways, because ERCOT's two actual
series disagree around sunrise and sunset (see README):
  avail  the headline: the higher of the two below
  hsl    ERCOT's availability figure (High Sustained Limit)
  gen    metered output, which is lower whenever plants are curtailed

Outputs
  results/p80_coverage.csv   hit rate overall and by slice, with counts and
                             95% intervals (days resampled, not hours)
  charts/p80_by_hour.png
  charts/p80_by_month.png
"""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.ticker import PercentFormatter

from common import (CHARTS, DATA, INK, INK_SOFT, RESULTS, SOURCE_COLOR, SOURCES,
                    boot_ci, style_axes)

P80_FLOOR_MW = 100
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def load(path: Path, vintage: str) -> pd.DataFrame:
    df = pd.read_csv(path, parse_dates=["date"])
    df["p80"], df["p50"] = df[f"p80_{vintage}"], df[f"p50_{vintage}"]
    before = len(df)
    df = df.dropna(subset=["p80", "p50", "avail"])
    print(f"{before - len(df)} of {before} hours dropped for missing forecast or actual")
    df = df[df["p80"] >= P80_FLOOR_MW].copy()
    df["hit"] = df["avail"] >= df["p80"]
    df["hit_hsl"] = df["hsl"] >= df["p80"]
    df["hit_gen"] = df["gen"] >= df["p80"]
    df["shortfall"] = (df["p80"] - df["avail"]).clip(lower=0)
    df["month"] = df["date"].dt.month
    return df


def summarise(g: pd.DataFrame) -> dict:
    # Resample days: per-day hit counts and hour counts, then the ratio.
    day = g.groupby("date")["hit"].agg(["sum", "count"]).to_numpy()
    low, high = boot_ci(len(day), lambda i: day[i, 0].sum() / day[i, 1].sum())
    misses = g[~g["hit"]]
    return {
        "hours": len(g), "days": g["date"].nunique(),
        "hit_rate": g["hit"].mean(), "ci_low": low, "ci_high": high,
        "hit_rate_hsl": g["hit_hsl"].mean(), "hit_rate_gen": g["hit_gen"].mean(),
        # Honest if 80% sits inside the interval.
        "verdict": ("too few days" if pd.isna(low) else
                    "over-promises" if high < 0.80 else
                    "over-cautious" if low > 0.80 else "consistent with 80%"),
        "avg_shortfall_mw_when_missed": misses["shortfall"].mean() if len(misses) else 0.0,
    }


def coverage_table(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for source in SOURCES:
        s = df[df["source"] == source]
        if s.empty:
            continue
        rows.append({"source": source, "slice": "overall", "value": "all", **summarise(s)})
        for he, g in s.groupby("hour_ending"):
            rows.append({"source": source, "slice": "hour_ending", "value": he, **summarise(g)})
        for m, g in s.groupby("month"):
            rows.append({"source": source, "slice": "month", "value": m, **summarise(g)})
    return pd.DataFrame(rows)


def chart(table: pd.DataFrame, slice_name: str, xlabel: str, title: str,
          out: Path, ticklabels=None) -> None:
    """Two stacked panels, wind over solar, each against the 80% line."""
    fig, axes = plt.subplots(2, 1, figsize=(9, 6.4), sharex=True, sharey=True)
    for ax, source in zip(axes, SOURCES):
        t = table[(table["source"] == source) & (table["slice"] == slice_name)]
        t = t.sort_values("value")
        x = t["value"].astype(int)
        color = SOURCE_COLOR[source]
        ax.axhline(0.80, color=INK_SOFT, linewidth=1, linestyle=(0, (4, 3)))
        ax.vlines(x, t["ci_low"], t["ci_high"], color=color, linewidth=1.5, alpha=0.45)
        ax.plot(x, t["hit_rate"], color=color, linewidth=2, marker="o", markersize=6,
                markeredgecolor="white", markeredgewidth=1.5)
        overall = table[(table["source"] == source) & (table["slice"] == "overall")].iloc[0]
        ax.set_title(f"{source.capitalize()}: {overall['hit_rate']:.0%} overall "
                     f"({overall['hours']:,} hours, {overall['days']} days)",
                     loc="left", fontsize=11, color=INK)
        ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    # Start the axis at 50% unless something falls lower.
    lowest = table.loc[table["slice"] == slice_name, "ci_low"].min()
    for ax in axes:
        ax.set_ylim(min(0.5, np.floor(lowest * 10) / 10), 1.02)
        style_axes(ax)
    axes[1].annotate("promised: 80%", xy=(1, 0.80), xycoords=("axes fraction", "data"),
                     xytext=(0, 5), textcoords="offset points", ha="right",
                     fontsize=9, color=INK_SOFT,
                     bbox=dict(facecolor="white", edgecolor="none", pad=1.5))
    axes[1].set_xlabel(xlabel)
    ticks = sorted(table.loc[table["slice"] == slice_name, "value"].astype(int).unique())
    axes[1].set_xticks(ticks)
    if ticklabels:
        axes[1].set_xticklabels([ticklabels[i - 1] for i in ticks])
    fig.suptitle(title, x=0.01, ha="left", fontsize=13, color=INK, fontweight="bold")
    fig.text(0.01, 0.005, "Share of hours where available output met or beat ERCOT's "
             "day-ahead P80. Bars: 95% interval from resampling days.\n"
             "Hours with a P80 under 100 MW are left out.",
             fontsize=8.5, color=INK_SOFT)
    fig.tight_layout(rect=(0, 0.05, 1, 0.96))
    out.parent.mkdir(exist_ok=True)
    fig.savefig(out, dpi=160)
    plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--hourly", type=Path, default=DATA / "hourly.csv")
    ap.add_argument("--out", type=Path, default=None,
                    help="write results/ and charts/ under this folder instead")
    ap.add_argument("--vintage", choices=["da", "2d"], default="da",
                    help="which forecast version to judge (default: day-ahead)")
    args = ap.parse_args()
    results = (args.out / "results") if args.out else RESULTS
    charts = (args.out / "charts") if args.out else CHARTS

    df = load(args.hourly, args.vintage)
    table = coverage_table(df)
    results.mkdir(parents=True, exist_ok=True)
    table.round(4).to_csv(results / "p80_coverage.csv", index=False)

    span = f"{df['date'].min():%-d %b} to {df['date'].max():%-d %b %Y}"
    chart(table, "hour_ending", "Hour of day (hour ending, Central time)",
          f"How often the '80% sure' estimate held, by hour ({span})",
          charts / "p80_by_hour.png")
    chart(table, "month", "Month",
          f"How often the '80% sure' estimate held, by month ({span})",
          charts / "p80_by_month.png", ticklabels=MONTHS)

    print(f"\n{span}")
    show = table[table["slice"] == "overall"].drop(columns=["slice", "value"])
    print(show.round(3).to_string(index=False))
    mid = df[df["hour_ending"].between(11, 16)].groupby("source")[
        ["hit", "hit_hsl", "hit_gen"]].mean()
    print("\nmidday only (hour ending 11 to 16), by way of measuring actual output:")
    print(mid.round(3).to_string())
    off = table[(table["slice"] != "overall") & table["verdict"].isin(
        ["over-promises", "over-cautious"])]
    print(f"\n{len(off)} hour/month slices whose interval excludes 80% "
          "(with ~40 slices tested, expect about 2 by chance alone):")
    if len(off):
        print(off[["source", "slice", "value", "hours", "days", "hit_rate",
                   "ci_low", "ci_high", "verdict"]].round(3).to_string(index=False))


if __name__ == "__main__":
    main()
