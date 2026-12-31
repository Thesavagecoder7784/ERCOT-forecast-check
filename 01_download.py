"""Step 1: download the data.

    python 01_download.py pdfs    # the daily risk reports (no key needed)
    python 01_download.py api     # forecasts and actuals (needs an ERCOT key)
    python 01_download.py build   # squash the API downloads into data/hourly.csv
    python 01_download.py         # all three

For the API, register at https://apiexplorer.ercot.com, subscribe to the
"Public API" product, and put these three lines in a file called .env:

    ERCOT_USERNAME=you@example.com
    ERCOT_PASSWORD=...
    ERCOT_SUBSCRIPTION_KEY=...

Everything is cached, so re-running only fetches what is missing.

What comes from where
  NP4-732-CD (wind) and NP4-737-CD (solar) are re-posted every hour. Each
  posting holds, for every delivery hour in view:
    STWPF / STPPF   the middle forecast
    WGRPP / PVGRPP  the "safe" estimate: 80% chance of at least this much
    HSL             what the fleet could have produced (ignores curtailment)
    GEN             what it actually produced
  The tests use `avail`: HSL, or GEN in the hours where GEN is higher.
  A delivery hour therefore has many forecast versions. `build` keeps two:
    da   the last one posted by 10:00 the day before (day-ahead market close)
    2d   the last one posted by 10:00 two days before (when the risk report
         for that day comes out)
"""
from __future__ import annotations

import os
import sys
import time
from datetime import date, datetime, timedelta

import pandas as pd
import requests

from common import DATA, END, RAW, SOURCES, START

PDF_URL = "https://www.ercot.com/files/docs/2021/11/22/forecast_variability_{d}.pdf"
PDF_DIR = RAW / "variability_pdfs"

API = "https://api.ercot.com/api/public-reports"
ENDPOINT = {
    "wind": "/np4-732-cd/wpp_hrly_avrg_actl_fcast",
    "solar": "/np4-737-cd/spp_hrly_avrg_actl_fcast",
}
# Lower-cased API field name -> our column name.
FIELDS = {
    "wind": {"stwpfsystemwide": "p50", "wgrppsystemwide": "p80",
             "hslsystemwide": "hsl", "gensystemwide": "gen"},
    "solar": {"stppfsystemwide": "p50", "pvgrppsystemwide": "p80",
              "hslsystemwide": "hsl", "gensystemwide": "gen"},
}
TOKEN_URL = ("https://ercotb2c.b2clogin.com/ercotb2c.onmicrosoft.com/"
             "B2C_1_PUBAPI-ROPC-FLOW/oauth2/v2.0/token")
CLIENT_ID = "fec253ea-0d06-4272-a5e6-b478baeecd70"   # public, from ERCOT's docs
PAUSE = 2.2          # seconds between calls; the limit is 30 a minute
CUTOFF_HOUR = 10     # forecast versions are frozen at 10:00


def days(start: date, end: date):
    d = start
    while d <= end:
        yield d
        d += timedelta(days=1)


# ---------------------------------------------------------------- PDFs

def download_pdfs() -> None:
    """One report per target day. Days with no report (ERCOT posts on weekdays
    only, so two target days a week are skipped) simply return no PDF."""
    PDF_DIR.mkdir(parents=True, exist_ok=True)
    session = requests.Session()
    session.headers["User-Agent"] = "Mozilla/5.0 (forecast-check research script)"
    got = missing = 0
    for d in days(START, min(END, date.today() + timedelta(days=2))):
        path = PDF_DIR / f"forecast_variability_{d}.pdf"
        if path.exists():
            got += 1
            continue
        r = session.get(PDF_URL.format(d=d), timeout=60)
        if r.ok and r.content[:4] == b"%PDF":
            path.write_bytes(r.content)
            got += 1
        else:
            missing += 1
        time.sleep(0.3)
    print(f"PDFs: {got} on disk, {missing} days with no report -> {PDF_DIR}")


# ---------------------------------------------------------------- API

class Ercot:
    def __init__(self) -> None:
        try:
            from dotenv import load_dotenv
            load_dotenv()
        except ImportError:
            pass
        try:
            self.user = os.environ["ERCOT_USERNAME"]
            self.password = os.environ["ERCOT_PASSWORD"]
            self.key = os.environ["ERCOT_SUBSCRIPTION_KEY"]
        except KeyError as e:
            sys.exit(f"Missing {e.args[0]}. See the top of this file for the "
                     "three lines to put in .env.")
        self.token = None
        self.token_time = 0.0
        self.last_call = 0.0

    def _auth(self) -> None:
        if self.token and time.time() - self.token_time < 50 * 60:
            return
        r = requests.post(TOKEN_URL, timeout=60, data={
            "username": self.user, "password": self.password,
            "grant_type": "password", "response_type": "id_token",
            "scope": f"openid {CLIENT_ID} offline_access", "client_id": CLIENT_ID,
        })
        if not r.ok:
            sys.exit(f"ERCOT login failed ({r.status_code}): {r.text[:300]}")
        self.token = r.json()["id_token"]
        self.token_time = time.time()

    def get(self, path: str, params: dict) -> pd.DataFrame:
        """Fetch every page of one query as a DataFrame."""
        frames, page = [], 1
        while True:
            self._auth()
            wait = PAUSE - (time.time() - self.last_call)
            if wait > 0:
                time.sleep(wait)
            r = requests.get(API + path, timeout=120,
                             params={**params, "size": 10000, "page": page},
                             headers={"Authorization": f"Bearer {self.token}",
                                      "Ocp-Apim-Subscription-Key": self.key})
            self.last_call = time.time()
            if r.status_code == 429:           # rate limited: back off, retry
                time.sleep(30)
                continue
            r.raise_for_status()
            body = r.json()
            cols = [f["name"] for f in body.get("fields", [])]
            frames.append(pd.DataFrame(body.get("data", []), columns=cols or None))
            if page >= body.get("_meta", {}).get("totalPages", 1):
                break
            page += 1
        return pd.concat(frames, ignore_index=True)


def download_api() -> None:
    """One file per source per delivery day: every version of that day's
    forecast posted from two days before to two days after."""
    api = Ercot()
    # A day is only final once its actuals have been posted, two days later.
    last = min(END, date.today() - timedelta(days=2))
    for source in SOURCES:
        out = RAW / "api" / source
        out.mkdir(parents=True, exist_ok=True)
        todo = [d for d in days(START, last) if not (out / f"{d}.csv").exists()]
        print(f"{source}: {len(todo)} days to fetch "
              f"(about {len(todo) * PAUSE / 60:.0f} min)")
        for i, d in enumerate(todo, 1):
            df = api.get(ENDPOINT[source], {
                "deliveryDateFrom": d, "deliveryDateTo": d,
                "postedDatetimeFrom": f"{d - timedelta(days=2)}T00:00:00",
                "postedDatetimeTo": f"{d + timedelta(days=2)}T23:59:59",
            })
            if df.empty:
                print(f"  {d}: no rows returned, skipped")
                continue
            df.to_csv(out / f"{d}.csv", index=False)
            if i % 25 == 0:
                print(f"  {i}/{len(todo)}")


# ---------------------------------------------------------------- build

def tidy_day(raw: pd.DataFrame, source: str) -> pd.DataFrame:
    """Turn one day's stack of postings into one row per delivery hour."""
    lower = {c.lower(): c for c in raw.columns}

    def col(name: str) -> str:
        if name not in lower:
            raise KeyError(f"{source}: no '{name}' field. Fields are: "
                           f"{sorted(raw.columns)}")
        return lower[name]

    df = pd.DataFrame({
        "posted": pd.to_datetime(raw[col("posteddatetime")]),
        "date": pd.to_datetime(raw[col("deliverydate")]).dt.date,
        "hour_ending": raw[col("hourending")].astype(str).str.extract(r"(\d+)")[0].astype(int),
    })
    for api_name, ours in FIELDS[source].items():
        df[ours] = pd.to_numeric(raw[col(api_name)], errors="coerce")
    df = df.sort_values("posted")

    rows = []
    for (d, he), g in df.groupby(["date", "hour_ending"]):
        row = {"source": source, "date": d, "hour_ending": he}
        for tag, back in (("da", 1), ("2d", 2)):
            cutoff = datetime.combine(d - timedelta(days=back),
                                      datetime.min.time()) + timedelta(hours=CUTOFF_HOUR)
            seen = g[(g["posted"] <= cutoff) & g["p50"].notna()]
            latest = seen.iloc[-1] if len(seen) else None
            row[f"p50_{tag}"] = latest["p50"] if latest is not None else None
            row[f"p80_{tag}"] = latest["p80"] if latest is not None else None
        # Actuals: the most recent posting that has them.
        for c in ("hsl", "gen"):
            have = g[g[c].notna()]
            row[c] = have.iloc[-1][c] if len(have) else None
        rows.append(row)
    return pd.DataFrame(rows)


def build() -> None:
    frames = []
    for source in SOURCES:
        files = sorted((RAW / "api" / source).glob("*.csv"))
        frames += [tidy_day(pd.read_csv(f), source) for f in files]
        print(f"{source}: {len(files)} days")
    if not frames:
        sys.exit("Nothing downloaded yet. Run: python 01_download.py api")
    hourly = pd.concat(frames, ignore_index=True)
    # The fall clock change repeats one hour; keep one row for it.
    hourly = hourly.drop_duplicates(["source", "date", "hour_ending"])
    # "Available" output is HSL, but never less than what was generated.
    # Around sunrise ERCOT's solar HSL reads below actual generation in nearly
    # every hour, which cannot be right; taking the larger of the two fixes it.
    hourly["avail"] = hourly[["hsl", "gen"]].max(axis=1)
    DATA.mkdir(exist_ok=True)
    hourly.to_csv(DATA / "hourly.csv", index=False)
    print(f"{len(hourly)} hours -> {DATA / 'hourly.csv'}")
    print("share of hours with each column filled:")
    print(hourly.drop(columns=["date", "hour_ending"]).groupby("source")
          .agg(lambda s: round(s.notna().mean(), 3)).to_string())


if __name__ == "__main__":
    steps = sys.argv[1:] or ["pdfs", "api", "build"]
    for step in steps:
        {"pdfs": download_pdfs, "api": download_api, "build": build}[step]()
