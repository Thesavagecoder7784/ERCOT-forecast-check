# Do ERCOT's wind and solar warnings hold up?

**Short answer: the "80% sure" estimate is safe, and for solar it is far safer than it says. The High, Medium and Low risk rating carries real signal for solar, though about as much as a simple rule would give. For wind I found no evidence that it adds anything, and a simple rule based on forecast size does better.**

## The question

ERCOT runs the Texas power grid. Every day it publishes two warnings about wind and solar.

The first is a "safe" estimate, called P80. ERCOT is saying there is an 80% chance that at least this much power will be available. If that is honest, reality should come in at or above it about 8 hours in 10.

The second is a risk rating. Two days ahead, ERCOT rates each day High, Medium or Low for how badly the forecast could miss.

Traders, power companies and battery operators plan around both. I could not find a public check of either. So I checked, for 16 May to 25 December 2026: 224 days of hourly data and 151 daily risk reports, all published by ERCOT.

## Why it matters

If the safe estimate is too cautious, the people who rely on it hold back more reserve power than they need, and that costs money. If the risk rating does not pick out the risky days, it cannot help anyone prepare for them. Both warnings are only useful if they mean what they say.

## Question 1: does "80% sure" hold 80% of the time?

It holds more often than that. All times are Central.

![How often the 80% estimate held, by hour](../charts/p80_by_hour.png)

**Wind: 84% of hours** (5,376 hours; range 81% to 86%), measured against HSL, ERCOT's figure for what the wind fleet could have produced. The whole range sits above 80%, so the estimate is a little more cautious than it claims. Between midnight and 5am it held 78% to 80% of the time; between 10am and 5pm, 85% to 88%. Using metered output in the few hours where it is higher than HSL changes the 84% by less than a tenth of a point.

**Solar: 92% to 98% of hours** (2,896 hours), depending on how actual output is measured: 92% against HSL, 96% against metered output, and 98% against the higher of the two in each hour. In the middle of the day, 10am to 4pm, it is 96% to 99.6% on every measure. An estimate that holds that often is not an 80% estimate. It is closer to a 95% estimate. Around midday it sits about 26% below ERCOT's own middle forecast.

The one exception is the first daylight hour, 6 to 7am, where the solar estimate held in only 60% of 50 hours. The misses there were small, about 40 MW on average.

Two notes on how these were counted.

1. **The range.** The 81% to 86% is a 95% range built by resampling whole days rather than single hours. Hours in the same day move together, so resampling hours would make the range look tighter than it is.
2. **No free hits.** Hours where the safe estimate was under 100 MW are left out. At night both the estimate and the output are zero, and zero against zero would count as a hit.

## Question 2: are "High risk" days actually worse?

For solar, yes, but a simple rule does nearly as well. For wind, no.

![Misses by risk rating](../charts/ratings_by_tier.png)

**What I measured.** For each rated day I took the worst on-peak hour: the largest gap between ERCOT's day-ahead middle forecast and what was actually available, counting only hours where the forecast was too high. I report it two ways: in megawatts (MW), and as a percentage of that day's peak forecast. For scale, ERCOT's fact sheet says one megawatt serves about 250 homes at peak, so 2,000 MW is about 500,000 homes.

**On peak** means 6am to 10pm Central, ERCOT's usual definition. The reports do not state the hours, so this is my reading.

**The days.** There are 151 reports. 14 use a newer morning and evening format (see the limits), which leaves 137. The first two, 16 and 17 May, drop out because the earlier-miss rule below needs the miss from three days before, and the record does not go back that far. That leaves 135.

**The score.** A rank correlation between the rating and the miss. It runs from -1 to +1. At +1, a higher rating always means a bigger miss. At 0 there is no link. Below 0 the ratings point the wrong way.

**The simple rules.** Each hands out High, Medium and Low exactly as often as ERCOT did.

- *Earlier miss:* rate a day by the miss three days before it. The report goes out two days ahead, so that is the latest full day's miss anyone knows.
- *Forecast size:* rate a day by how much output is forecast, pointed whichever way works better. For solar that turns out to be "small forecast, high risk": cloudy days are the uncertain ones.

| On peak, 135 days | Low days | Medium days | High days | ERCOT's score (95% range) | Earlier-miss rule | Forecast-size rule |
|---|---|---|---|---|---|---|
| Solar, miss in % | 3.3% | 5.8% | 10.5% | 0.40 (0.23 to 0.54) | -0.02 | 0.33 |
| Solar, miss in MW | 1,110 | 1,820 | 2,270 | 0.26 (0.09 to 0.43) | 0.01 | 0.15 |
| Wind, miss in % | 12.4% | 13.6% | 12.3% | 0.00 (-0.17 to 0.16) | 0.11 | 0.29 |
| Wind, miss in MW | 1,830 | 2,070 | 2,290 | 0.13 (-0.04 to 0.30) | 0.09 | 0.15 |

Solar: 24 Low, 58 Medium and 53 High days. Wind: 40, 65 and 30.

Three findings.

1. **The solar rating carries real signal.** Misses on High days are about three times those on Low days as a share of the forecast, and twice in megawatts. When I shuffled the ratings at random, fewer than 1 shuffle in 5,000 scored as well as the real ones. It clearly beats the earlier-miss rule.
2. **Much of that signal is the same as "low forecast, more uncertain".** The forecast-size rule scores 0.33 against ERCOT's 0.40 in percentage terms, and 0.15 against 0.26 in megawatts. ERCOT is ahead on both, but not clearly: in resampling, the simple rule matched or beat it 15% of the time in percentages and 6% of the time in megawatts. The percentage score also flatters both, because dividing by a small forecast inflates the misses on cloudy days.
3. **For wind, the rating does not pick out the risky days, even though they can be picked out.** In percentage terms, Low, Medium and High wind days missed by about the same amount (score 0.00), and a random shuffle did as well as the real ratings about half the time. Yet the simple forecast-size rule scores 0.29: low-wind days miss by a bigger share. Some of that is the small-forecast effect described above, but it means there is risk to find. In megawatts the rating scores 0.13 and the forecast-size rule 0.15.

One fairness point on the megawatt tiers. ERCOT labels Low as "under 1,500 MW". On Low days the worst on-peak hour stayed under 1,500 MW on 79% of solar days and 45% of wind days. I do not know that ERCOT means the worst hour, so my measure may be stricter than theirs.

## The limits

1. **Seven months, one summer.** Winter storms and spring wind are not in the record. The record stops at 25 December; the last six days of the year will be added in January.
2. **Two ERCOT figures differ at the edges of the day.** ERCOT publishes both available solar and metered solar output, each described as an hourly average. Available reads below metered at sunrise and above it at sunset. In 93% of those hours it sits between the previous hour's metered figure and the current one, as if it reflected conditions about ten minutes earlier. That fits a timing offset of about ten minutes, but ERCOT describes both figures as hourly averages, so the cause is open. I used the higher of the two in each hour and checked every result on each figure alone. The solar finding in question 1 holds on all three. The solar rating scores 0.28 to 0.40 in percentage terms across the three; in megawatts it is 0.26 on my measure and under 0.10 on either ERCOT figure alone, which is why the headline uses percentages.
3. **Available, not delivered.** Question 1 measures what wind and solar could have produced. Against metered output the wind estimate held in 71% of hours, but metered output falls whenever ERCOT orders wind to cut back, so that figure reflects grid decisions rather than the forecast.
4. **One choice of forecast.** ERCOT updates its forecast every hour. I judged the one from 10am the day before, which the day-ahead market trades on. The forecast from two days before gives the same picture (solar 0.38, wind 0.02, in percentage terms).
5. **One definition of a miss.** The worst on-peak hour, against the middle forecast, with on peak taken as 6am to 10pm. Other definitions could give other answers.
6. **The simple rules had a head start.** They were given ERCOT's proportions and, for forecast size, the better direction, both chosen after seeing the data. A rule fixed in advance would do a little worse.
7. **Not every rating could be tested.** Solar off-peak was rated Low on every day, so there is nothing to compare. From mid-November, 14 reports switched to "Morning peak" and "Evening peak" without saying which hours those are; 14 days is too few to say anything. One report was filed under the wrong date (the file for 7 August holds the report for 9 August), so 7 August has no rating.
8. **I do not know how ERCOT builds the rating** or which forecast it has in mind. If it means something other than the published forecast, my test is harder on it than it deserves.

Data: ERCOT public reports NP4-732-CD and NP4-737-CD and the Forecast Variability Report. Code and result tables: https://github.com/Thesavagecoder7784/ERCOT-forecast-check
