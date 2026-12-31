"""Step 4 (question 2): are "High risk" days actually worse?

    python 04_test_ratings.py

The miss
  ERCOT's tiers are defined in MW of "over forecast": the forecast promised
  more than showed up. So for each rated day, period and source:
      miss = the largest hourly (middle forecast - available output) within
             the rated period's hours, or 0 if the forecast was never too high.
  The forecast is the day-ahead one (use --vintage 2d for the one that was
  live when the rating came out).
  The miss is scored twice: in MW, and as a percentage of the largest
  forecast in the period. The percentage version stops a rating from looking
  clever just because sunny, high-output days have bigger misses in MW.

The score
  Spearman rank correlation between the rating (Low < Medium < High) and the
  miss. It runs from -1 to +1: +1 means higher ratings always go with bigger
  misses, 0 means no link, negative means the ratings point the wrong way.

Two simple rivals, each handing out Low/Medium/High in exactly the same
proportions as ERCOT so the comparison is like for like
  Earlier miss    rank days by the miss three days before the target day.
                  The rating is issued two days ahead, so that is the latest
                  full day's miss anyone could have known.
  Forecast size   rank days by how much output was forecast (two days ahead),
                  pointed whichever way scores better: "big days are risky"
                  or "small days are risky". If ERCOT cannot beat this, its
                  rating says little beyond the size of the forecast.

How sure
  - Shuffle test: ratings are shuffled 5,000 times; `shuffle_p` is the share
    of shuffles that score at least as well as the real ratings.
  - Intervals and gaps: days are resampled 2,000 times. `gap_p` is the share
    of resamples in which ERCOT does not beat the rival.

Each period is tested on its own. Pooling on-peak with off-peak would reward
a rating just for knowing that solar misses are small at night.

Outputs
  results/ratings_by_tier.csv   counts and misses per tier, ERCOT and rivals
  results/ratings_skill.csv     scores, shuffle test, gaps to each rival
  charts/ratings_by_tier.png    on-peak misses by tier
"""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker
import numpy as np
import pandas as pd

from common import (CHARTS, DATA, HIGH_MW, INK, INK_SOFT, MEDIUM_MW, PERIOD_HOURS,
                    RESULTS, SEED, SOURCES, TIERS, boot_ci, spearman, style_axes)

RANK = {t: i for i, t in enumerate(TIERS)}
RIVALS = ("Earlier miss", "Forecast size")
RATERS = ("ERCOT",) + RIVALS
MEASURES = {"mw": "miss_mw", "pct": "miss_pct"}
MIN_DAYS = 30          # below this, no verdict is given
PCT_FLOOR_MW = 100     # no percentage when the forecast is smaller than this
N_SHUFFLE = 5000
RATER_STYLE = {"ERCOT": dict(color="#6a4ce2", mfc="#6a4ce2"),
               "Forecast size": dict(color="#8a8a8a", mfc="white")}


def daily(hourly: pd.DataFrame, vintage: str, actual: str) -> pd.DataFrame:
    """Per source, day and period: the miss in MW and %, and forecast size.
    Days with any hour of the period missing are left out."""
    h = hourly.assign(over=hourly[f"p50_{vintage}"] - hourly[actual],
                      fc=hourly[f"p50_{vintage}"])
    rows = []
    for period, hours in PERIOD_HOURS.items():
        g = h[h["hour_ending"].isin(hours)].groupby(["source", "date"])
        d = pd.DataFrame({
            "miss_mw": g["over"].max().clip(lower=0),
            "peak_fc": g["fc"].max(),
            "size": g["p50_2d"].max(),
            "hours": g["over"].count(),
        })
        d = d[d["hours"] == len(hours)].drop(columns="hours")
        d["miss_pct"] = np.where(d["peak_fc"] >= PCT_FLOOR_MW,
                                 100 * d["miss_mw"] / d["peak_fc"], np.nan)
        rows.append(d.reset_index().assign(period=period))
    return pd.concat(rows, ignore_index=True)


def build_table(ratings: pd.DataFrame, days: pd.DataFrame) -> pd.DataFrame:
    """One row per rated day x period x source."""
    long = ratings.melt(id_vars=["target_date", "period"], value_vars=list(SOURCES),
                        var_name="source", value_name="ERCOT")
    key = ["source", "target_date", "period"]
    df = long.merge(days.rename(columns={"date": "target_date"}), on=key, how="left")
    earlier = days.assign(target_date=days["date"] + pd.Timedelta(days=3))
    earlier = earlier.rename(columns={"miss_mw": "earlier_mw", "miss_pct": "earlier_pct"})
    return df.merge(earlier[key + ["earlier_mw", "earlier_pct"]], on=key, how="left")


def same_proportions(values: pd.Series, ercot: pd.Series) -> pd.Series:
    """Turn a rival's numbers into tiers, giving out exactly as many Low,
    Medium and High as ERCOT did. Note this ranks over the whole period, which
    a real-time rule could not do; it errs in the rival's favour."""
    counts = ercot.value_counts().reindex(TIERS, fill_value=0)
    order = values.rank(method="first").astype(int) - 1
    labels = np.repeat(TIERS, counts.to_numpy())
    return pd.Series(labels[order.to_numpy()], index=values.index)


def shuffle_p(rating: np.ndarray, miss: np.ndarray, observed: float) -> float:
    rng = np.random.default_rng(SEED)
    hits = sum(spearman(rng.permutation(rating), miss) >= observed
               for _ in range(N_SHUFFLE))
    return (hits + 1) / (N_SHUFFLE + 1)


def analyse(df: pd.DataFrame):
    """Returns (by-tier table, skill table)."""
    tier_rows, skill_rows = [], []
    for (source, period), g0 in df.groupby(["source", "period"]):
        for measure, col in MEASURES.items():
            g = g0.dropna(subset=[col, f"earlier_{measure}", "size"]).copy()
            n = len(g)
            if n == 0:
                continue
            g["Earlier miss"] = same_proportions(g[f"earlier_{measure}"], g["ERCOT"])
            miss = g[col].to_numpy()
            # Point the forecast-size rule whichever way scores better: "big
            # days are risky" or "small days are risky". Choosing after the
            # fact favours the rule, which is the fair direction to err in.
            big = same_proportions(g["size"], g["ERCOT"])
            small = same_proportions(-g["size"], g["ERCOT"])
            big_wins = spearman(big.map(RANK), miss) >= spearman(small.map(RANK), miss)
            g["Forecast size"] = big if big_wins else small
            size_rule = "big forecast = High" if big_wins else "small forecast = High"
            ranks = {r: g[r].map(RANK).to_numpy() for r in RATERS}

            for rater in RATERS:
                for tier in TIERS:
                    m = miss[g[rater].to_numpy() == tier]
                    low, high = boot_ci(len(m), lambda i: m[i].mean())
                    row = {"source": source, "period": period, "measure": measure,
                           "rater": rater, "tier": tier, "days": len(m),
                           "mean_miss": m.mean() if len(m) else np.nan,
                           "ci_low": low, "ci_high": high,
                           "median_miss": np.median(m) if len(m) else np.nan}
                    if measure == "mw" and len(m):
                        row["share_under_1500"] = (m < MEDIUM_MW).mean()
                        row["share_over_3000"] = (m > HIGH_MW).mean()
                    tier_rows.append(row)

            e = ranks["ERCOT"]
            r_e = spearman(e, miss)
            ci = boot_ci(n, lambda i: spearman(e[i], miss[i]))
            row = {"source": source, "period": period, "measure": measure, "days": n,
                   "ercot_score": round(r_e, 4) + 0, "ercot_ci_low": ci[0], "ercot_ci_high": ci[1],
                   "shuffle_p": np.nan if np.isnan(r_e) else shuffle_p(e, miss, r_e),
                   "forecast_size_rule": size_rule}
            beats, ties = [], []
            for rival in RIVALS:
                tag = rival.lower().replace(" ", "_")
                d = ranks[rival]
                r_d = spearman(d, miss)
                rng = np.random.default_rng(SEED)
                gaps = np.array([spearman(e[i], miss[i]) - spearman(d[i], miss[i])
                                 for i in (rng.integers(0, n, n) for _ in range(2000))])
                gaps = gaps[~np.isnan(gaps)]
                row.update({
                    f"{tag}_score": r_d, f"gap_vs_{tag}": r_e - r_d,
                    f"gap_vs_{tag}_ci_low": np.quantile(gaps, 0.025) if len(gaps) else np.nan,
                    f"gap_vs_{tag}_ci_high": np.quantile(gaps, 0.975) if len(gaps) else np.nan,
                    f"gap_vs_{tag}_p": (gaps <= 0).mean() if len(gaps) else np.nan,
                })
                (beats if len(gaps) and (gaps <= 0).mean() < 0.05 else ties).append(rival)
            if n < MIN_DAYS:
                verdict = "too few days to say"
            elif np.isnan(r_e):
                verdict = "cannot test: ERCOT gave every day the same rating"
            elif row["shuffle_p"] >= 0.05:
                verdict = "no clear link between rating and miss"
            else:
                verdict = "linked to misses"
                if beats:
                    verdict += "; beats " + " and ".join(b.lower() for b in beats)
                if ties:
                    verdict += "; not clearly better than " + " or ".join(
                        t.lower() for t in ties)
            row["verdict"] = verdict
            skill_rows.append(row)
    return pd.DataFrame(tier_rows), pd.DataFrame(skill_rows)


def chart(tiers: pd.DataFrame, skill: pd.DataFrame, period: str, span: str,
          out: Path) -> None:
    """On-peak miss by tier, as % of forecast, ERCOT beside the forecast-size rule."""
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.8), sharey=True)
    x = np.arange(len(TIERS))
    for ax, source in zip(axes, SOURCES):
        sel = (tiers["source"] == source) & (tiers["period"] == period) & (
            tiers["measure"] == "pct")
        for rater, shift in zip(RATER_STYLE, (-0.13, 0.13)):
            t = tiers[sel & (tiers["rater"] == rater)].set_index("tier").reindex(TIERS)
            st = RATER_STYLE[rater]
            ax.vlines(x + shift, t["ci_low"], t["ci_high"], color=st["color"],
                      linewidth=1.5, alpha=0.5)
            ax.plot(x + shift, t["mean_miss"], linestyle="none", marker="o",
                    markersize=9, color=st["color"], mfc=st["mfc"], mew=2,
                    label="ERCOT's rating" if rater == "ERCOT"
                    else "Simple rule (rate by forecast size)")
        n = tiers[sel & (tiers["rater"] == "ERCOT")].set_index("tier")["days"].reindex(TIERS)
        ax.set_xticks(x)
        ax.set_xticklabels([f"{t}\n{int(d)} days" for t, d in zip(TIERS, n)])
        ax.set_xlim(-0.5, len(TIERS) - 0.5)
        s = skill[(skill["source"] == source) & (skill["period"] == period)
                  & (skill["measure"] == "pct")].iloc[0]
        ax.set_title(f"{source.capitalize()}: rank correlation {round(s['ercot_score'], 2) + 0:.2f} "
                     f"(simple rule {round(s['forecast_size_score'], 2) + 0:.2f})",
                     loc="left", fontsize=11, color=INK)
        ax.set_ylim(bottom=0)
        ax.yaxis.set_major_locator(matplotlib.ticker.MultipleLocator(5))
        ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0f}%")
        style_axes(ax)
    axes[0].set_ylabel("Average worst over-forecast\n(% of the period's peak forecast)")
    axes[0].legend(frameon=False, fontsize=9, loc="upper left", labelcolor=INK_SOFT)
    fig.suptitle(f"Do misses grow with the risk rating? {period}, {span}",
                 x=0.01, ha="left", fontsize=13, color=INK, fontweight="bold")
    fig.text(0.01, 0.005, "Dots: average of each day's largest hourly over-forecast "
             "(day-ahead middle forecast minus available output), within on-peak hours.\n"
             "Bars: 95% interval from resampling days. The simple rule rates "
             "low-forecast days High and gives out each rating as often as ERCOT did.", fontsize=8.5, color=INK_SOFT)
    fig.tight_layout(rect=(0, 0.07, 1, 0.94))
    out.parent.mkdir(exist_ok=True)
    fig.savefig(out, dpi=160)
    plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--hourly", type=Path, default=DATA / "hourly.csv")
    ap.add_argument("--ratings", type=Path, default=DATA / "ratings.csv")
    ap.add_argument("--out", type=Path, default=None,
                    help="write results/ and charts/ under this folder instead")
    ap.add_argument("--vintage", choices=["da", "2d"], default="da")
    ap.add_argument("--actual", choices=["avail", "hsl", "gen"], default="avail",
                    help="what counts as actual output (default: avail)")
    args = ap.parse_args()
    results = (args.out / "results") if args.out else RESULTS
    charts = (args.out / "charts") if args.out else CHARTS

    hourly = pd.read_csv(args.hourly, parse_dates=["date"])
    ratings = pd.read_csv(args.ratings, parse_dates=["target_date"])
    df = build_table(ratings, daily(hourly, args.vintage, args.actual))
    rated = len(df)
    df = df.dropna(subset=["miss_mw", "earlier_mw"])
    print(f"{rated} ratings; {rated - len(df)} dropped because the day itself or "
          f"the day three days earlier has no data; {len(df)} left")

    tiers, skill = analyse(df)
    results.mkdir(parents=True, exist_ok=True)
    tiers.round(3).to_csv(results / "ratings_by_tier.csv", index=False)
    skill.round(4).to_csv(results / "ratings_skill.csv", index=False)
    span = f"{df['target_date'].min():%-d %b} to {df['target_date'].max():%-d %b %Y}"
    chart(tiers, skill, "On peak", span, charts / "ratings_by_tier.png")

    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 30)
    big = skill[skill["days"] >= MIN_DAYS]
    print(f"\n{span}\n\nERCOT's ratings, misses by tier (periods with {MIN_DAYS}+ days):")
    show = tiers[(tiers["rater"] == "ERCOT") & tiers["period"].isin(big["period"])]
    print(show.drop(columns="rater").round(2).to_string(index=False))
    print("\nScores (rank correlation with the real miss):")
    print(big.drop(columns="verdict").round(3).to_string(index=False))
    print()
    print(skill[["source", "period", "measure", "days", "verdict"]].to_string(index=False))


if __name__ == "__main__":
    main()
