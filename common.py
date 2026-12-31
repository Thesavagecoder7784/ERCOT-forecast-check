"""Shared settings and helpers for the four scripts."""
from __future__ import annotations

from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "data" / "raw"          # downloads, not committed
DATA = ROOT / "data"                 # tidy tables built from the downloads
RESULTS = ROOT / "results"           # result tables
CHARTS = ROOT / "charts"             # PNG charts

START = date(2026, 5, 16)            # first day of the tabular risk-report format
END = date(2026, 12, 31)

SOURCES = ("wind", "solar")
TIERS = ("Low", "Medium", "High")

# Which hours (hour ending, Central time) each rated period covers.
# On/off peak is ERCOT's standard definition. From mid-November 14 reports rate
# "Morning peak" and "Evening peak" instead, and the reports do not say which
# hours those mean, so the two windows below are OUR ASSUMPTION.
ON_PEAK_HOURS = range(7, 23)
PERIOD_HOURS = {
    "On peak": set(ON_PEAK_HOURS),
    "Off peak": set(range(1, 25)) - set(ON_PEAK_HOURS),
    "Morning peak": set(range(6, 11)),     # assumed: hour ending 6 to 10
    "Evening peak": set(range(17, 23)),    # assumed: hour ending 17 to 22
}

# Tier thresholds printed in every report, in MW of "over forecast" error.
MEDIUM_MW = 1500
HIGH_MW = 3000

N_BOOT = 2000
SEED = 7

# Chart colours: one fixed colour per source.
INK = "#191919"
INK_SOFT = "#666666"
GRID = "#e6e6e6"
SOURCE_COLOR = {"wind": "#257de0", "solar": "#f47230"}


def tier_from_mw(mw: float) -> str | None:
    """Apply ERCOT's own published thresholds to a MW miss."""
    if pd.isna(mw):
        return None
    if mw > HIGH_MW:
        return "High"
    if mw >= MEDIUM_MW:
        return "Medium"
    return "Low"


def boot_ci(n: int, stat, n_boot: int = N_BOOT, level: float = 0.95):
    """95% interval for a statistic by resampling n units with replacement.

    `stat(idx)` gets an array of row positions and returns a number. The unit
    is always a whole day: hours within a day move together, so resampling
    single hours would make every interval far too narrow.
    Returns (nan, nan) with fewer than 2 units.
    """
    if n < 2:
        return (np.nan, np.nan)
    rng = np.random.default_rng(SEED)
    out = np.array([stat(rng.integers(0, n, n)) for _ in range(n_boot)], dtype=float)
    if np.isnan(out).all():
        return (np.nan, np.nan)
    alpha = (1 - level) / 2
    return tuple(np.nanquantile(out, [alpha, 1 - alpha]))


def spearman(a, b) -> float:
    """Rank correlation; nan if either side has no variation."""
    a, b = pd.Series(a).rank().to_numpy(), pd.Series(b).rank().to_numpy()
    if len(a) < 3 or a.std() == 0 or b.std() == 0:
        return np.nan
    return float(np.corrcoef(a, b)[0, 1])


def style_axes(ax):
    """Quiet axes: no box, light horizontal grid, grey tick labels."""
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(GRID)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(colors=INK_SOFT, length=0)
    ax.xaxis.label.set_color(INK_SOFT)
    ax.yaxis.label.set_color(INK_SOFT)
