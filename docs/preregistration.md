# Pre-registration: the live phase, 5 January to 31 March 2027

**Status: Locked.** The lock date is the date of the commit that put this file on `main`; that commit is the public record that every rule below was fixed before the data it is tested on. Nothing in this file changes after that commit; any later change goes in a dated "Deviations" section at the bottom, with the reason.

## Why

The audit (May to December 2026) found three things. I chose how to test them after seeing the data, so they are findings, not tests. This phase tests them on data that did not exist when the rules were written, and adds my own daily forecasts, published before the market closes and graded in public.

## The window

- **Target days:** 5 January 2027 to 31 March 2027, Central time. Days before 5 January are not used, because January's first days were already public when this was written.
- **Reports:** every Forecast Variability Report whose target day falls in the window.
- **Interim updates** are published weekly and are descriptive only. Pass or fail is called once, on data to 31 March, with the final run on or after 3 April (actuals post two days late).

## Data and definitions (as in the audit, now fixed)

| Item | Rule |
|---|---|
| Forecasts | NP4-732-CD (wind) and NP4-737-CD (solar), system-wide: STWPF/STPPF (middle, P50) and WGRPP/PVGRPP (the 80% estimate, P80) |
| Forecast version | The last posting at or before 10:00 Central the day before delivery (day-ahead market close). The two-day-ahead version is reported as a check, not graded |
| Actual output | `avail` = the higher of HSL and GEN in each hour. HSL alone and GEN alone are reported beside it for every result |
| Hours | Hour ending, Central prevailing time. In the spring clock change (14 March) the missing hour is simply absent |
| On peak | Hour ending 7 to 22 (6am to 10pm), every day |
| Morning / evening peak | Hour ending 6 to 10 and 17 to 22. ERCOT does not say which hours it means; these are my assumption, and days rated this way are reported separately and not graded |
| Floor for question 1 | Hours where P80 is under 100 MW are not counted |
| Floor for percentages | No percentage miss when the period's largest P50 is under 100 MW |
| Missing data | An hour with no forecast or no actual is dropped. A day missing any hour of the rated period is dropped. A day with no report, or a report for the wrong date, has no rating |
| Intervals | 95%, resampling whole days, 2,000 resamples, seed 7 |

## Question 1: the 80% estimate

A hit is an hour where `avail` is at or above the day-ahead P80.

## Question 2: the risk rating

- **Miss:** for each rated day, source and period, the largest hourly (day-ahead P50 minus `avail`) within the period's hours, or 0 if the forecast was never too high. Scored in MW and as a percentage of the period's largest P50. **The percentage is the headline.**
- **Score:** Spearman rank correlation between the rating (Low < Medium < High) and the miss. On peak only for grading.
- **The simple rule, now fixed in advance:** rank days by the two-day-ahead forecast size, **small forecast = High**, for both sources and both measures, handing out Low, Medium and High in the same proportions as ERCOT. (In the audit I picked the direction after seeing which scored better. That choice is now locked.)
- **Earlier-miss rule:** rank days by the miss three days before, same proportions. Reported, not graded.
- **Shuffle test:** 5,000 shuffles of the ratings; `shuffle_p` is the share scoring at least as well as the real ones.

## The predictions

Graded on the headline measure and the day-ahead forecast. **Inconclusive** if fewer than 30 rated days (predictions 3 and 4) or 20 days of hours (predictions 1 and 2) are left after the rules above.

| # | Prediction | Pass if |
|---|---|---|
| 1 | Solar's 80% estimate is too cautious | hit rate at least 90% |
| 2 | Wind's 80% estimate is close to honest | hit rate between 75% and 90% |
| 3 | The solar rating carries signal | on-peak % score above 0 and `shuffle_p` under 0.05 |
| 4 | The wind rating adds nothing beyond forecast size | on-peak % score no higher than the fixed simple rule's |

Each is reported as pass, fail or inconclusive, with the number and its interval, whatever the result.

## My own daily forecasts

Every day, by 9:00 Central, an automatic job publishes, for the next operating day:

1. **Target 1: my own 80% estimate** for wind and for solar, every hour. It is ERCOT's latest P50 multiplied by a factor, one per source and hour of day, equal to the 20th percentile of (`avail` / day-ahead P50) over the previous 60 days with actuals, counting only hours where P50 is at least 100 MW. Hours where P50 is under 100 MW get ERCOT's own P80. Graded on the same hours and rules as question 1, by hit rate (aim: 80%) and by quantile (pinball) loss at the 20th percentile, beside ERCOT's P80. **I beat ERCOT** if my hit rate is closer to 80% **and** my loss is lower; if only one holds, it is a split.
2. **Target 2: my own risk rating** (Low, Medium or High) for wind and for solar, on peak. My expected miss is the day's largest on-peak P50 times the median on-peak percentage miss over the previous 60 days with actuals, same source. ERCOT's thresholds turn it into a rating: Medium from 1,500 MW, High above 3,000 MW. Graded with the same Spearman score as ERCOT's rating, percentage miss as the headline, on the days both exist. **I beat ERCOT** if my score is higher.

Each forecast is committed to this repository before 10:00 Central; the commit time is the proof. A day the job fails counts as a missed forecast and is shown as missing, never filled in later.

## Deviations

None yet.
