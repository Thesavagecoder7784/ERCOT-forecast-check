"""Step 2: read the risk reports into one table.

    python 02_read_pdfs.py

Each report is a one-page PDF rating one target day, two days ahead:

    Updated September 29, 2026
    10/01/2026    Load forecast   Wind     Solar   Net load
    On peak       Low             Medium   High    High
    Off peak      Low             Medium   Low     Medium

From mid-November some reports rate "Morning peak" and "Evening peak"
instead; those labels are kept as they are.

Output: data/ratings.csv, two rows per report (one per period).
Any PDF that doesn't fit the pattern is listed in data/ratings_unparsed.csv
rather than guessed at.
"""
from __future__ import annotations

import re

import pandas as pd
import pdfplumber

from common import DATA, RAW

PDF_DIR = RAW / "variability_pdfs"
TIER = r"(Low|Medium|High)"
ROW = re.compile(rf"(On peak|Off peak|Morning peak|Evening peak)\s+{TIER}\s+{TIER}\s+{TIER}\s+{TIER}", re.I)
TARGET = re.compile(r"(\d{1,2}/\d{1,2}/\d{4})\s+Load forecast", re.I)
ISSUED = re.compile(r"Updated\s+([A-Z][a-z]+ \d{1,2}, \d{4})")


def parse(text: str) -> list[dict]:
    """Return the two rating rows in one report, or raise ValueError."""
    target, issued = TARGET.search(text), ISSUED.search(text)
    rows = ROW.findall(text)
    if not target or not issued:
        raise ValueError("no target date or 'Updated' date")
    if sorted(r[0].lower() for r in rows) not in (["off peak", "on peak"],
                                                  ["evening peak", "morning peak"]):
        raise ValueError(f"expected two period rows, got {[r[0] for r in rows]}")
    return [{
        "target_date": pd.to_datetime(target.group(1), format="%m/%d/%Y").date(),
        "issued_date": pd.to_datetime(issued.group(1), format="%B %d, %Y").date(),
        "period": period.capitalize(),
        "load": load.capitalize(), "wind": wind.capitalize(),
        "solar": solar.capitalize(), "net_load": net.capitalize(),
    } for period, load, wind, solar, net in rows]


def main() -> None:
    good, bad = [], []
    for path in sorted(PDF_DIR.glob("*.pdf")):
        try:
            with pdfplumber.open(path) as pdf:
                text = "\n".join(page.extract_text() or "" for page in pdf.pages)
            rows = parse(text)
            # The file name carries the target date too. When the two disagree
            # the page itself is trusted, and the row is flagged.
            note = ("" if str(rows[0]["target_date"]) in path.name
                    else "file name gives a different date")
            good += [{**r, "file": path.name, "note": note} for r in rows]
        except Exception as e:  # keep going; one bad PDF shouldn't stop the run
            bad.append({"file": path.name, "problem": str(e)})

    DATA.mkdir(exist_ok=True)
    ratings = pd.DataFrame(good)
    dupes = ratings[ratings.duplicated(["target_date", "period"], keep=False)]
    if len(dupes):
        raise SystemExit(f"Two reports for the same day:\n{dupes.to_string()}")
    ratings.to_csv(DATA / "ratings.csv", index=False)
    pd.DataFrame(bad, columns=["file", "problem"]).to_csv(
        DATA / "ratings_unparsed.csv", index=False)

    print(f"{ratings['target_date'].nunique() if len(ratings) else 0} reports read, "
          f"{len(bad)} could not be read (see data/ratings_unparsed.csv)")
    if len(ratings):
        lead = (pd.to_datetime(ratings["target_date"])
                - pd.to_datetime(ratings["issued_date"])).dt.days
        print("days between report and target day:",
              lead.value_counts().sort_index().to_dict())
        flagged = ratings.loc[ratings["note"] != "", "file"].unique()
        if len(flagged):
            print("file name and page disagree on the date:", list(flagged))
        print("\nhow often each rating was given:")
        counts = pd.DataFrame({c: ratings.groupby("period")[c].value_counts()
                               for c in ("wind", "solar")}).fillna(0).astype(int)
        print(counts.to_string())


if __name__ == "__main__":
    main()
