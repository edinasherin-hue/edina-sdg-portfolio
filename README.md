# AquaGrow: Intelligent Rainwater Allocation Under Water Scarcity

*A simulation-based study comparing allocation strategies for multi-zone irrigation*

## What changed in this version (26 December 2026, second pass)

The first pass fixed three defects (units, pairing, rainfall calibration). This
pass fixes the one that was left open: **Experiment 3 never actually tested a
forecast.** Its "rain signal" was an independent coin flip, so it could only
show that a worthless signal is worth nothing. Six things changed.

1. **The forecast is real now.** The reserve rule is driven by a forecast built
   from the Madurai record: the month's rain-day probability, and the chance of
   rain after a wet day versus after a dry day. It is scored on the same weather
   it is used on, so the paper can state its skill (82% accuracy against a 73%
   coin flip; it catches 48% of rain days). The old coin flip and a perfect
   forecast are kept as the two ends of the scale, so forecast quality is now a
   controlled variable rather than an unknown.
2. **The rainfall model was flat across the year.** It spread Madurai's 74 rain
   days evenly over 365 days, which is not what Madurai does: 40% of its rain
   falls in October-December and January gets 7 mm. Rainfall now follows the
   published monthly record and has wet and dry spells (a two-state Markov
   chain). Monthly and annual totals are unchanged at 925.5 mm and 74 rainy days.
3. **Experiments 1 and 2 were still using a stale signal.** They fired the
   reserve on a hardcoded 0.35 chance, written when the rainfall model also used
   0.35. Once the rainfall was recalibrated to 0.20, that signal was reserving
   water far more often than rain actually came. Both now use the same forecast
   as Experiment 3, from one shared simulation module, so this cannot drift again.
4. **Experiment 2 had the reserve switched on.** Every AquaGrow arm was carrying
   a mechanism that costs water, which depressed all of them and blurred the
   priority comparison it exists to make. The reserve is now off in Experiment 2;
   Experiment 3 is where it is tested.
5. **Experiment 1 now separates AquaGrow's two mechanisms.** Priority-weighted
   allocation and the rain reserve are different ideas. Measured together, the
   reserve hides what the allocation logic is worth, so there are now four arms:
   Baseline, Fair-share, AquaGrow (allocation only), and AquaGrow + reserve.
6. **Every scenario used to start on 1 January**, the driest month of the Madurai
   year, so every result was a January result. Start days are now spread across
   the year and each point is an annual average. Paired differences and t
   statistics are reported, because every arm sees identical weather.

The old result files are kept. `old-results/` holds the results from before the
first pass, and `old-results/2026-12-26-before-forecast-fix/` holds the results
from between the two passes. Nothing was deleted, and the old numbers are not
comparable with these: the weather model and the scenario start dates both
changed.

## Research Question

How should limited harvested rainwater be allocated among competing irrigation
zones under different levels of water scarcity, priority differences, and
rainfall uncertainty?

AquaGrow is evaluated as **one allocation strategy among several**, not a
predetermined winner. The goal is to find the conditions under which each
strategy actually performs best.

## The Strategies

1. **Baseline**: fixed-threshold, fixed dose, first-come-first-served
2. **Fair-share**: equal proportional split among needy zones, no priority or
   rain awareness
3. **AquaGrow**: priority-weighted allocation (moisture deficit × crop priority)
4. **AquaGrow + reserve**: the same allocation, holding part of the tank back
   when the forecast expects rain

The two components of AquaGrow are measured separately, because Experiment 3
shows the reserve costs water and would otherwise hide what the allocation logic
is worth.

## Rainfall Model

Rainfall is generated from a real climate record rather than an invented one.

- **Source:** Dharani, C., Maragatham, N., Geethalakshmi, V., Ramanathan, S. P.
  and Kannan, B. (2023). *Crop Planning using Rainfall Variability and
  Probability Analysis for Madurai District of Tamil Nadu.* Indian Journal of
  Agricultural Research 57(6): 740-747. https://doi.org/10.18805/IJARe.A-6030
- **From the paper (Madurai district, 11 raingauges, 1982-2021):** mean annual
  rainfall **925.5 mm**, mean **74 rainy days**, and the monthly breakdown in
  Table 4 and Fig 5.
- **Derived:** each month's rain-day probability is its rainy days divided by its
  days, and each month's mean depth on a rainy day is its rainfall divided by its
  rainy days. A rainy day is 2.5 mm or more (the paper's definition), so depth is
  drawn from an exponential distribution conditioned to be at least 2.5 mm and
  rescaled to keep the month's mean.
- **Check:** `python3 rainfall.py` prints the monthly comparison, the implied
  annual total and a simulation of the model. Annual totals come out at 925.5 mm
  by construction and 921.9 mm by simulation.

| Month | Record mm | Model mm | Record rainy days | Model rainy days | Mean depth on a rain day (mm) | P(rain) |
|---|---|---|---|---|---|---|
| 1 | 6.6 | 6.6 | 1 | 1.0 | 6.6 | 0.0323 |
| 2 | 7.3 | 7.3 | 1 | 1.0 | 7.3 | 0.0357 |
| 3 | 19.3 | 19.3 | 2 | 2.0 | 9.7 | 0.0645 |
| 4 | 41.4 | 41.4 | 5 | 5.0 | 8.3 | 0.1667 |
| 5 | 84.4 | 84.4 | 6 | 6.0 | 14.1 | 0.1935 |
| 6 | 47.0 | 47.0 | 5 | 5.0 | 9.4 | 0.1667 |
| 7 | 93.3 | 93.3 | 9 | 9.0 | 10.4 | 0.2903 |
| 8 | 120.1 | 120.1 | 9 | 9.0 | 13.3 | 0.2903 |
| 9 | 137.4 | 137.4 | 11 | 11.0 | 12.5 | 0.3667 |
| 10 | 176.0 | 176.0 | 13 | 13.0 | 13.5 | 0.4194 |
| 11 | 134.9 | 134.9 | 8 | 8.0 | 16.9 | 0.2667 |
| 12 | 57.8 | 57.8 | 4 | 4.0 | 14.4 | 0.129 |

Catchment is 12 m² of roof at a runoff coefficient of 0.80, so the average
harvest is 925.5 × 12 × 0.80 ≈ **8,885 litres a year** (about 24 L a day on
average, arriving in bursts of about 120 L).

**Wet and dry spells.** Rain clusters: a rainy day is likelier to be followed by
another than a dry day is. Rain-day occurrence is a two-state Markov chain,
parameterised so that the long-run frequency is exactly each month's probability
and `k = 1` gives independent days (the old model). `k = 0.6` is used by default.
It is a modelling choice, not a fitted constant. The paper reports weekly, not
daily, wet-spell statistics, and weekly aggregation cannot separate daily
persistence. Experiment 3 therefore sweeps `k` from 1.0 to 0.4 and reports the
result at every setting, so no conclusion rests on the choice.

**Limitation.** The model reproduces the record's annual and monthly totals, but
it produces more wet weeks than the record does: 73% of growing-season weeks
clear 10 mm against the paper's 58%, because the exponential daily depth puts
more mass on single events above 10 mm than real daily rainfall does. The
allocation results depend on litres delivered, not on that statistic, but the
paper should say so, and replacing the depth model with the actual daily series
is listed as further work.

## The Rain Forecast

A forecast is only meaningful if it is defined, so `forecast.py` defines the ones
the experiments use and scores them on the weather they were used on.

- **Zero-skill coin flip**: a coin flip at the month's rain-day probability. It
  knows the season and nothing about the current spell. This is what the
  previous version used.
- **Season + persistence**: the probability implied by the Madurai record: the
  month, and whether it rained today. The best a forecast can do from those two
  inputs, so it is an upper bound for statistical forecasting here.
- **Perfect**: knows tomorrow's outcome. Not achievable; the ceiling on what any
  forecast could be worth.
- **Inverted**: the season+persistence forecast with its advice reversed: it
  reserves when rain is *unlikely*. A diagnostic, to separate a bad forecast from
  a trigger pointing the wrong way.

| Climate | Forecast | Accuracy % | Hit rate % | False alarm % | Brier skill score | Days the rule would reserve % | Of those, rain arrived % |
|---|---|---|---|---|---|---|---|
| Madurai (record) | zero-skill | 72.6 | 32.0 | 18.2 | -0.956 | 20.8 | 28.5 |
| Madurai (record) | season+persistence | 82.4 | 48.2 | 9.8 | 0.144 | 16.9 | 52.7 |
| Madurai (record) | perfect | 100.0 | 100.0 | 0.0 | 1.0 | 18.5 | 100.0 |
| Madurai (record) | inverted | 17.6 | 60.8 | 92.2 | -3.534 | 86.4 | 13.0 |
| wetter | zero-skill | 64.8 | 64.9 | 35.4 | -0.277 | 49.8 | 63.3 |
| wetter | season+persistence | 78.9 | 78.5 | 20.7 | 0.471 | 48.8 | 78.1 |
| wetter | perfect | 100.0 | 100.0 | 0.0 | 1.0 | 48.5 | 100.0 |
| wetter | inverted | 21.1 | 21.5 | 79.3 | -1.057 | 51.2 | 20.3 |
| much wetter | zero-skill | 69.2 | 77.4 | 44.5 | 0.157 | 65.1 | 74.4 |
| much wetter | season+persistence | 80.9 | 87.6 | 30.3 | 0.633 | 66.2 | 82.9 |
| much wetter | perfect | 100.0 | 100.0 | 0.0 | 1.0 | 62.6 | 100.0 |
| much wetter | inverted | 19.1 | 12.4 | 69.7 | -0.691 | 33.8 | 22.9 |

The season+persistence forecast is a real forecast but not a good one: it beats
the coin flip on every measure and beats the seasonal base rate (skill score
0.14), yet it still misses more than half the rain days. The perfect forecast is
the ceiling, not a proposal.

## Experiment 1: Scarcity Curve

**Question:** how does demand satisfaction change as tank capacity increases, for
each strategy? Ten capacities from 10 L to 150 L, 40 scenarios per capacity per
strategy, all arms on identical weather, start days spread across the year.

| Tank (L) | Baseline % | Fair-share % | AquaGrow % | AquaGrow + reserve % |
|---|---|---|---|---|
| 10 | 1.8 | 2.7 | 2.8 | 2.4 |
| 20 | 4.1 | 6.4 | 6.5 | 5.4 |
| 30 | 6.4 | 12.7 | 13.0 | 10.5 |
| 40 | 7.9 | 20.3 | 20.6 | 17.5 |
| 50 | 8.9 | 27.6 | 27.8 | 25.8 |
| 60 | 9.8 | 33.1 | 33.4 | 32.4 |
| 75 | 11.1 | 41.2 | 41.3 | 40.5 |
| 100 | 12.5 | 52.9 | 52.9 | 52.1 |
| 125 | 13.9 | 63.0 | 62.9 | 62.7 |
| 150 | 14.5 | 70.5 | 70.5 | 70.4 |

Paired difference against Baseline, in percentage points, with the paired t
statistic:

| Tank (L) | Fair-share vs Baseline (t) | AquaGrow vs Baseline (t) | AquaGrow + reserve vs Baseline (t) |
|---|---|---|---|
| 10 | 0.88 (t=9.23) | 0.92 (t=9.03) | 0.59 (t=6.67) |
| 20 | 2.35 (t=5.13) | 2.46 (t=5.31) | 1.32 (t=4.89) |
| 30 | 6.28 (t=4.58) | 6.56 (t=4.75) | 4.05 (t=3.92) |
| 40 | 12.4 (t=5.66) | 12.69 (t=5.74) | 9.63 (t=5.46) |
| 50 | 18.69 (t=6.35) | 18.85 (t=6.41) | 16.85 (t=6.25) |
| 60 | 23.34 (t=7.08) | 23.62 (t=7.18) | 22.62 (t=7.04) |
| 75 | 30.12 (t=8.38) | 30.23 (t=8.43) | 29.37 (t=8.3) |
| 100 | 40.42 (t=10.37) | 40.43 (t=10.39) | 39.59 (t=10.15) |
| 125 | 49.11 (t=12.75) | 49.07 (t=12.75) | 48.84 (t=12.66) |
| 150 | 55.99 (t=14.82) | 56.01 (t=14.84) | 55.86 (t=14.76) |

**Finding:** splitting the water beats fixed dosing by a wide margin at every
capacity. At 40 L, Fair-share reaches 20.3% against Baseline's 7.9%; at 150 L,
70.5% against 14.5%. Baseline never gets above 14.5% even with all the water it
can use, because it only serves whichever zone happens to fall below its fixed
threshold and gives it a fixed dose, so it ignores the other zones and never
credits itself for water beyond what a zone needed.

AquaGrow's allocation logic and Fair-share are within 0.3 points of each other at
every capacity. The priority weighting redistributes water rather than adding
any (Experiment 2 shows what that redistribution is worth). Adding the reserve
costs most at a 40 L tank, where it drops AquaGrow from 20.6% to 17.5%, 3.1
points, and the gap narrows as the tank grows, for the reason Experiment 3
isolates.

## Experiment 2: Priority Sensitivity

**Question:** does priority weighting help Zone A (the highest-priority zone) when
the weight gap is made more aggressive? Tested at a 40 L tank, 40 paired
scenarios per configuration, reserve off, weights fixed before running.

| Configuration | Weights (C/B/A) | Overall satisfaction % | Fairness % | Zone A satisfaction % | Zone A vs fair-share (t) |
|---|---|---|---|---|---|
| Fair-share (no priority) | no priority | 20.3 | 19.5 | 13.2 | 0.0 (t=0.0) |
| AquaGrow P1 (0.8/1.0/1.5) | 0.8 / 1.0 / 1.5 | 20.6 | 19.1 | 15.8 | 2.57 (t=7.31) |
| AquaGrow P2 (0.5/1.0/2.0) | 0.5 / 1.0 / 2.0 | 20.9 | 18.5 | 18.0 | 4.78 (t=7.55) |
| AquaGrow P3 (0.5/1.0/3.0) | 0.5 / 1.0 / 3.0 | 21.1 | 18.1 | 19.4 | 6.22 (t=7.91) |
| AquaGrow P4 (0.2/1.0/4.0) | 0.2 / 1.0 / 4.0 | 21.4 | 16.6 | 20.8 | 7.6 (t=8.22) |

**Finding:** priority weighting works, and its price is fairness. With the
original mild weights Zone A gains 2.6 points over Fair-share (13.2% to 15.8%,
t = 7.3). Widening the gap takes Zone A to 20.8% at P4, a gain of 7.6 points,
while the least-satisfied zone falls from 19.5% to 16.6% and overall satisfaction
moves barely at all (20.3% to 21.4%). The trade-off is monotone in the weight
spread, which is what makes it usable: a designer can pick a point on it.

The previous version reported that the mild weights "weren't strong enough to
move the prioritized zone". With the reserve no longer dragging every AquaGrow
arm down, they do move it, by a small but statistically solid amount.

## Experiment 3: Rain Forecast Quality & Reserve Strategy

**Question:** does rain-awareness help, and how much does the quality of the
forecast matter?

Three climates (Madurai's record at 925.5 mm a year, and two wetter ones at
2,245 mm and 2,887 mm that scale the rain-day frequency and keep the event size),
four forecasts, six reserve fractions from 0% to 50% of the tank, 40 paired
scenarios per cell at a 40 L tank.

Mean demand satisfaction at Madurai's recorded rainfall:

| Forecast | 0% reserve | 10% reserve | 20% reserve | 30% reserve | 40% reserve | 50% reserve |
|---|---|---|---|---|---|---|
| zero-skill | 20.6 | 20.3 | 19.9 | 19.4 | 18.6 | 17.6 |
| season+persistence | 20.6 | 19.9 | 18.9 | 17.5 | 15.7 | 14.3 |
| perfect | 20.6 | 19.6 | 18.4 | 16.8 | 14.8 | 12.9 |
| inverted | 20.6 | 20.3 | 19.9 | 19.3 | 18.3 | 16.8 |

Paired change against no reserve, season+persistence forecast, in percentage
points:

| Climate | 0% reserve | 10% reserve | 20% reserve | 30% reserve | 40% reserve | 50% reserve |
|---|---|---|---|---|---|---|
| Madurai (record) | 0.0 | -0.68 | -1.66 | -3.06 | -4.88 | -6.33 |
| wetter | 0.0 | -0.55 | -1.46 | -2.83 | -6.07 | -11.03 |
| much wetter | 0.0 | -0.61 | -1.52 | -2.76 | -5.39 | -10.33 |

**Finding 1: reserving never helps, in any climate, at any forecast quality.**
Satisfaction falls at every step as the reserve grows, in all 12 climate x
forecast combinations tested, and the paired t statistics at Madurai run from
-3.1 at a 10% reserve to -3.7 at 50%. No combination shows a gain.

**Finding 2: a better forecast makes it worse.** At a 50% reserve, a zero-skill
signal costs 3.0 points; the season+persistence forecast costs 6.3; a perfect
forecast costs 7.7. This is the opposite of the intuition that a better forecast
should make rain-awareness pay, and the skill table says why: the zero-skill
signal's reserve days are followed by rain only 28.5% of the time, the
season+persistence forecast's 52.7%, and the perfect forecast's 100%. When rain
does arrive the next day the tank refills to capacity and the water that was held
back is lost to overflow. A better forecast does not tell you when to save water;
it tells you, with increasing precision, exactly when saving water will be thrown
away.

**Finding 3: the trigger points the wrong way, but reversing it does not rescue
the rule.** The inverted forecast, which reserves before dry days, keeps its water
(only 13% of its reserve days are followed by rain) and loses least of the three
informed arms, but it still loses, 3.8 points at a 50% reserve. Holding water
back only ever delays it; it never creates more. In this model the objective adds
up water delivered, so any water held is water that arrives later or not at all,
and a tank that refills on every rain day converts "later" into "lost".

**Finding 4: the cost depends on the season, and it is worst when it matters
most.** At a 50% reserve: -2.1 points in the dry season (Jan-May), -8.4 in the
southwest monsoon, -10.9 in the northeast monsoon, which is Madurai's main
rainy season and the one a reserve would be meant to bridge.

| Season the scenario starts in | Scenarios | 0% reserve | 10% reserve | 20% reserve | 30% reserve | 40% reserve | 50% reserve |
|---|---|---|---|---|---|---|---|
| dry (Jan-May) | 17 | 11.6 | 11.4 | 11.0 | 10.7 | 10.1 | 9.5 |
| southwest monsoon (Jun-Sep) | 13 | 23.5 | 22.6 | 21.0 | 18.6 | 16.6 | 15.0 |
| northeast monsoon (Oct-Dec) | 10 | 32.2 | 31.0 | 29.6 | 27.8 | 24.2 | 21.3 |
| all | 40 | 20.6 | 19.9 | 18.9 | 17.5 | 15.7 | 14.3 |

**Finding 5: the conclusion does not depend on the persistence parameter.** At
`k = 1.0` (independent days, the old rainfall model) the season+persistence
forecast never reaches the 50% trigger (the wettest month's daily rain
probability is 42%), so the reserve never fires and the arms are identical. That
is worth stating plainly: under the old rainfall model this forecast would never
have reserved anything, and the reserve only ever fired because a coin flip told
it to. At every persistent setting the reserve costs water and never gains any.

| Persistence k | Forecast | 0% reserve | 20% reserve | 40% reserve |
|---|---|---|---|---|
| k=1.0 | zero-skill | 19.5 | 18.9 | 17.8 |
| k=1.0 | season+persistence | 19.5 | 19.5 | 19.5 |
| k=0.8 | zero-skill | 20.4 | 19.9 | 18.8 |
| k=0.8 | season+persistence | 20.4 | 19.9 | 19.2 |
| k=0.6 | zero-skill | 20.6 | 19.9 | 18.6 |
| k=0.6 | season+persistence | 20.6 | 18.9 | 15.7 |
| k=0.4 | zero-skill | 20.3 | 19.3 | 18.2 |
| k=0.4 | season+persistence | 20.3 | 17.6 | 14.8 |

**Finding 6: the cost shrinks with tank size, but never turns into a gain.**
With the season+persistence forecast at Madurai's rainfall, a 50% reserve costs
6.3 points in a 40 L tank, 1.8 in a 100 L tank, 0.2 in a 200 L tank and nothing
measurable in a 400 L tank, because by then the tank is large enough that the
held water is not lost to overflow. But a large tank also means the tank is no
longer the constraint (satisfaction is 79.9% at 200 L and 97.4% at 400 L), so
there is nothing left for a reserve to protect. The experiment never reaches the
combination that would let a reserve pay: a tank big enough not to overflow, with
supply still tight.

| Tank | 0% reserve | 10% reserve | 20% reserve | 30% reserve | 40% reserve | 50% reserve |
|---|---|---|---|---|---|---|
| 40L tank | 20.6 | 19.9 | 18.9 | 17.5 | 15.7 | 14.3 |
| 100L tank | 52.9 | 52.7 | 52.4 | 52.1 | 51.6 | 51.1 |
| 200L tank | 79.9 | 79.9 | 79.9 | 79.8 | 79.8 | 79.7 |
| 400L tank | 97.4 | 97.4 | 97.4 | 97.4 | 97.4 | 97.4 |

## What This Means for the Paper

**Claims that now stand, with evidence:**

1. **Splitting water between zones beats fixed dosing by a wide margin at every
   level of scarcity** (Experiment 1, paired, t > 3.9 in every row).
2. **Priority weighting buys the prioritized zone at a measurable cost in
   fairness, and the trade-off is monotone in the weight spread** (Experiment 2,
   t > 7 for every Zone A comparison).
3. **A rain reserve of this form never helps, at any forecast quality, in any
   climate tested, at any tank size tested** (Experiment 3).
4. **Better forecast quality makes the reserve worse, not better, and the reason
   is mechanical**: the water held back is lost to overflow when the tank refills
   on the next rain day, and a better forecast identifies those days more
   precisely.

**Claims from the previous version that no longer stand:**

- *"The reserve experiment tests how a reserve rule behaves when the signal is
  worthless."* It tested a coin flip, and the finding was about the coin flip.
  With a real forecast the reserve does worse, which is a stronger and more
  useful result.
- *"AquaGrow is never higher than Fair-share."* With the reserve removed, the two
  are equal in overall satisfaction within 0.3 points, and AquaGrow is clearly
  ahead on the prioritized zone.
- *"The original mild weights weren't strong enough to move the prioritized
  zone."* They move it by 2.6 points (t = 7.3). The previous comparison was
  measured with a water-costing reserve switched on in every AquaGrow arm.
- All previous absolute numbers. The weather model is now seasonal and scenarios
  no longer all start on 1 January, so 17.1% / 60.6% / 94.6% cannot be compared
  with 20.6% / 58.2% / 70.8%. Only the direction of the reserve effect is
  comparable, and it is unchanged.

**What the paper should say about the reserve:** not "reserves are wrong", but
"a reserve that holds water back ahead of expected rain cannot help when the tank
refills on rain days and the objective adds up water delivered. Under those
conditions every litre held back is a litre delivered later or lost, so a better
forecast only makes the loss more certain. A reserve would need a different
objective (for example, protecting the worst day rather than the average) or a
tank that cannot refill between storms."

## Files

- `allocation_algorithm.py`: `Zone` class and all three allocation strategies
- `rainfall.py`: seasonal rainfall generator calibrated to the Madurai record
- `forecast.py`: the four rain forecasts and the skill scoring
- `simulation.py`: the shared day loop, scenario pairing and start days
- `experiment_1_scarcity_curve.py`: tank capacity sweep (10 L-150 L), four arms
- `experiment_2_priority_sensitivity.py`: weight configuration sweep at 40 L
- `experiment_3_rainfall_probability_reserve.py`: climate × forecast × reserve,
  plus season, tank size and persistence sweeps
- `rainfall_calibration_results.csv`: monthly model against the record
- `scarcity_curve_results.csv`, `priority_sensitivity_results.csv`,
  `forecast_uncertainty_results.csv`, `forecast_skill_results.csv`,
  `reserve_by_season_results.csv`, `reserve_robustness_results.csv`: results
- `index.html`: one-page summary of the project and results, opens in any browser
- `old-results/`: the results from before the 26 December fixes, and
  `old-results/2026-12-26-before-forecast-fix/`: the results from between the
  two passes, both kept for comparison

## How to Run

```bash
python3 rainfall.py                              # calibration check, writes rainfall_calibration_results.csv
python3 forecast.py                              # forecast skill check
python3 experiment_1_scarcity_curve.py
python3 experiment_2_priority_sensitivity.py
python3 experiment_3_rainfall_probability_reserve.py
```

No dependencies beyond the Python standard library. Every experiment is
deterministic: the same seeds give the same numbers.

## Directions for Further Work

- Test a reserve under an objective that is not additive, for example penalising
  the worst zone-day, or a wilting threshold, where holding water back could
  plausibly be worth something
- Test a configuration where the tank is large relative to a rain event but supply
  is still tight (small catchment, large demand), which is the only place a
  reserve could pay in this model
- Sweep the forecast's 50% decision threshold, which sets how often the rule
  fires, to map the loss against firing frequency
- Replace the exponential daily-depth model with the actual daily rainfall series
  for Madurai, which would also fix the over-prediction of wet weeks
- Extend the priority sensitivity test across multiple tank capacities, not just
  40 L

## What I Practiced Building This

- Designing and running a proper sensitivity analysis instead of tuning parameters
  until a desired result appeared
- Catching my own units error by checking one zone-day by hand against the
  simulator's own soil model
- Calibrating a synthetic model against a published climate record, month by
  month, instead of picking convenient numbers
- Building a forecast that can be scored, and reporting its skill honestly
  instead of asserting that it works
- Discovering that a design decision was wrong in the opposite direction to the
  one I expected, and following the mechanism rather than the intuition
- Separating "when does X help" from "does X always win" as the actual research
  contribution
