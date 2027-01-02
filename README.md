# ERCOT forecast check

ERCOT, which runs the Texas power grid, publishes two warnings about wind and solar every day. This project checks whether they hold up.

1. **The "safe" estimate (P80).** ERCOT says there is an 80% chance that at least this much wind or solar will be available. Does reality come in at or above it about 80% of the time?
2. **The risk rating.** Two days ahead, ERCOT rates each day High, Medium or Low for how badly the forecast could miss. Are the misses actually bigger on High days, and does the rating beat a simple rule anyone could apply?

Period covered: 16 May to 25 December 2026. The season runs to 31 December; the last six days will be added in January, once ERCOT has published them.

## What I found (16 May to 25 December 2026)

- **Wind P80 held in 84% of hours** (95% interval 81% to 86%), measured against HSL. A little more cautious than it claims.
- **Solar P80 held in 93% to 98% of hours**, depending on how actual output is measured; 96% to 99.6% at midday. Far more cautious than an 80% label implies.
- **The solar rating carries real signal, about as much as a simple rule.** On peak, the worst miss averages 3.3% of the day's peak forecast on Low days and 10.5% on High days. Rank correlation 0.40 (0.23 to 0.54) in percentage terms and 0.26 (0.09 to 0.43) in MW; fewer than 1 random shuffle in 5,000 does as well. Rating low-forecast days High scores 0.33 and 0.15, and ERCOT's lead over it is not clear (the rule matches or beats it in 15% and 6% of resamples).
- **No evidence the wind rating adds anything beyond forecast size.** Rank correlation 0.00 (-0.17 to 0.16) in percentage terms and 0.13 (-0.04 to 0.30) in MW, against 0.29 and 0.15 for the forecast-size rule.

**Live phase, 5 January to 31 March 2027:** the rules and predictions are fixed in advance in [docs/preregistration.md](docs/preregistration.md).

Write-up: [https://thesavagecoder7784.github.io/projects/ercot-check/](https://thesavagecoder7784.github.io/projects/ercot-check/) (source in [docs/writeup.md](docs/writeup.md)). Tables: `results/`. Charts: `charts/`.

## How to run

```
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

python 01_download.py      # reports, forecasts and actuals
python 02_read_pdfs.py     # reports -> data/ratings.csv
python 03_test_p80.py      # question 1
python 04_test_ratings.py  # question 2
python 05_site_charts.py   # charts for the website page
```

`01_download.py` needs a free ERCOT account. Register at <https://apiexplorer.ercot.com>, subscribe to the Public API product, copy `.env.example` to `.env` and fill in your username, password and subscription key. The forecast download takes about 20 minutes because ERCOT limits requests to 30 a minute. It can be stopped and restarted; it only fetches what is missing.

Tables land in `results/`, charts in `charts/`.

### Updating the website page

The case study page lives in the website repository at `projects/ercot-check/index.html`. Its two charts are drawn from the tables in `results/`, so after a re-run:

```
python 05_site_charts.py --page ../thesavagecoder7784.github.io/projects/ercot-check/index.html
```

That swaps the new charts into the page in place (between its `<!-- chart:hour -->` and `<!-- chart:tier -->` markers) and prints the headline figures. The numbers in the page's text are written by hand: compare them with the printout and edit any that changed, then commit and push the website repository.

## Data

| What | ERCOT source | Field |
|---|---|---|
| "Safe" estimate (P80) | NP4-732-CD (wind), NP4-737-CD (solar) | WGRPP, PVGRPP |
| Middle forecast | same | STWPF, STPPF |
| What could have been produced | same | HSL (ignores curtailment) |
| Risk ratings | Forecast Variability Report, one PDF per target day | Wind and Solar columns |

## Choices that affect the answer

- **Which forecast.** ERCOT re-issues its forecast every hour. Both tests judge the day-ahead one: the last version posted by 10:00 the day before. Pass `--vintage 2d` to use the version from two days before instead.
- **"Actual" means available, not delivered.** A wind farm told to switch off should not count as a forecast miss, so output is measured as what the fleet could have produced.
- **Two ERCOT actuals differ at sunrise and sunset.** Available solar (HSL) reads below metered output (GEN) in over 90% of sunrise hours and above it at sunset (1.3 to 1.9 times). ERCOT describes both as hourly averages. In 93% of those hours HSL sits between the previous hour's GEN and the current hour's, weighted about 15% to 20% towards the previous hour, as if it reflected conditions roughly ten minutes earlier. The pattern follows the sun across the 1 November clock change, and both columns come from the same row of the same file, so it is not a join error here. That fits a timing offset of about ten minutes, but ERCOT describes both figures as hourly averages, so the cause is open. The tests use `avail`, the higher of HSL and GEN, and report results on each alone as well (`hit_rate_hsl`, `hit_rate_gen` in test 1; `--actual hsl` or `--actual gen` in test 2). The solar rating's MW score depends on this choice: 0.26 on my measure, under 0.10 on either ERCOT figure alone, which is why the headline uses percentages (0.28 to 0.40 on all three).
- **Metered output is not used for the headline.** Against GEN the wind P80 held in 71% of hours, but GEN falls whenever ERCOT curtails wind, so that reflects grid decisions rather than the forecast.
- **No free hits.** Test 1 leaves out hours where P80 is under 100 MW. At night forecast and output are both zero.
- **A day's miss** is the largest hourly over-forecast (middle forecast minus available output) within the rated period's hours. It is scored in MW and as a percentage of the period's peak forecast. The percentage is the headline, so a rating gets no credit for big days simply being bigger.
- **On peak** is taken as hour ending 7 to 22 (6am to 10pm Central), ERCOT's usual definition; the reports do not state the hours. Of 151 reports, 14 use the morning and evening format and the first two days (16 and 17 May) have no miss three days earlier for the earlier-miss rule, which leaves 135 on-peak days.
- **The score** is the Spearman rank correlation between rating and miss, from -1 to +1.
- **Two simple rivals.** One rates a day by the miss three days earlier (the rating comes out two days ahead, so that is the latest full day's miss known). The other rates it by forecast size, pointed whichever way scores better (for solar: small forecast = High). Each gives out Low, Medium and High in the same proportions as ERCOT. Both choices are made after seeing the data, which favours the rivals.
- **Uncertainty.** Intervals are 95% and resample whole days, not hours, because hours in the same day move together. The link between rating and miss is also checked by shuffling the ratings 5,000 times.

## Data and credit

All data is published by ERCOT. Raw downloads (API files and PDFs) are not in this repository; `01_download.py` fetches them. Only the derived result tables in `results/` and the charts are included; `02_read_pdfs.py` rebuilds the ratings table from the reports.

## Known issues in the reports

- **14 reports use different periods.** From 18 November, 14 of the 151 reports rate "Morning peak" and "Evening peak" instead of "On peak" and "Off peak". The reports do not say which hours these mean. The code assumes hour ending 6–10 and 17–22 (`PERIOD_HOURS` in `common.py`) and tests them separately; with 14 days they cannot show much either way.
- **One report is filed under the wrong date.** The file named for 7 August contains the report for 9 August (issued 7 August). The page is trusted over the file name. There is no report for 7 August.
- **Solar off-peak is always "Low"** (137 of 137), so that rating cannot be tested.
- **Two target days a week have no report.** ERCOT posts on weekdays only.
