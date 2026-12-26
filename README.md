# AquaGrow — Intelligent Rainwater Allocation Under Water Scarcity 

*A simulation-based study comparing allocation strategies for multi-zone irrigation*

## What changed in this version (26 December 2026)

Three defects were found in the code and the experiments were rerun. The old
result files are kept in `old-results/` so the earlier numbers are still there.

1. **Water requirement had a units error.** `required_litres()` divided the
   moisture deficit by the zone's *target moisture* instead of converting
   points of moisture into litres. The simulator applies 0.8 points per litre,
   so one point costs 1.25 L. The old formula under-requested water by 1.25x for
   Zone A, 1.7x for Zone B and 3.1x for Zone C, which made zones look satisfied
   when they were still below target.
2. **Experiment 2 was not paired.** The fair-share arm used seeds `2000+i` while
   the AquaGrow arms used `3000+i`, so any difference between them could have
   been weather noise. Every arm now runs on the same 40 weather streams.
3. **The rainfall model was not Madurai's rainfall.** It used a 0.35 daily rain
   probability and a uniform 5-40 mm depth, which implies **2,874 mm a year**
   against Madurai's real 925.5 mm. Rainfall now comes from `rainfall.py`,
   calibrated to the published Madurai record (below).

Experiments 2 and 3 now also report standard deviations, so the results can be
plotted with error bars.

## Research Question

How should limited harvested rainwater be allocated among competing irrigation zones under different levels of water scarcity, priority differences, and rainfall uncertainty?

AquaGrow is evaluated as **one allocation strategy among several**, not a predetermined winner — the goal is to find the conditions under which each strategy actually performs best.

## The Three Core Strategies

1. **Baseline** — fixed-threshold, fixed dose, first-come-first-served
2. **Fair-share** — equal proportional split among needy zones, no priority or rain awareness
3. **AquaGrow** — priority-weighted allocation (moisture deficit × crop priority) with a rain-signal reserve

## Rainfall Model

Rainfall is generated from a real climate record rather than an invented one.

- **Source:** Dharani, C., Maragatham, N., Geethalakshmi, V., Ramanathan, S. P. and Kannan, B. (2023). *Crop Planning using Rainfall Variability and Probability Analysis for Madurai District of Tamil Nadu.* Indian Journal of Agricultural Research 57(6): 740-747. https://doi.org/10.18805/IJARe.A-6030
- **From the paper (Madurai district, 1982-2021):** mean annual rainfall **925.5 mm**, mean **74 rainy days** a year.
- **Derived:** rain-day probability 74/365 = **0.2027** per day; mean depth on a rainy day 925.5/74 = **12.5 mm**, drawn from an exponential distribution.
- **Check:** `python3 rainfall.py` prints the model's implied annual rainfall, which comes out at about 925 mm.

Catchment is 12 m² of roof at a runoff coefficient of 0.80, so the average
harvest is 925.5 × 12 × 0.80 ≈ **8,885 litres a year** (about 24 L a day on
average, arriving in bursts).

## Experiment 1 — Scarcity Curve

**Question:** How does demand satisfaction change as tank capacity increases, for each strategy?

Tested tank capacities from 10L to 150L, 40 independent 30-day scenarios per capacity per strategy. All three strategies run on the same 40 weather streams at a given capacity.

| Tank (L) | Baseline % | Fair-share % | AquaGrow % |
|---|---|---|---|
| 10 | 1.9 | 2.7 | 2.7 |
| 20 | 3.8 | 5.4 | 5.3 |
| 30 | 5.9 | 9.1 | 9.1 |
| 40 | 7.7 | 18.0 | 17.6 |
| 50 | 8.4 | 22.1 | 21.9 |
| 60 | 10.5 | 32.5 | 32.3 |
| 75 | 12.1 | 43.0 | 42.6 |
| 100 | 13.8 | 60.9 | 60.6 |
| 125 | 15.5 | 73.1 | 72.5 |
| 150 | 17.4 | 85.8 | 85.7 |

**Finding:** Fair-share and AquaGrow track each other closely across the *entire* range, both far ahead of Baseline at every capacity. Baseline never gets above ~17% satisfaction even with abundant water, because it only ever serves whichever zone happens to be below its fixed threshold and ignores what the other zones need — and it never gets credit for over-delivering water beyond what a zone actually needed. AquaGrow is never higher than Fair-share at any tank size; the largest gap is 0.4 points at 40 L, which is well inside the spread of the 40 scenarios (±11.6 at that capacity), so that difference is noise.

## Experiment 2 — Priority Sensitivity

**Question:** Does AquaGrow's priority-weighting help Zone A (highest priority) when the weight gap between zones is made more aggressive? Tested at 40L tank (steep part of the scarcity curve), 40 scenarios per configuration, paired across every configuration. Weight configurations were fixed *before* running the experiment, not tuned afterward to force a result.

| Configuration | Weights (C/B/A) | Overall Satisfaction % | Fairness % | Zone A Satisfaction % |
|---|---|---|---|---|
| Fair-share (no priority) | — | 13.8 | 12.8 | 8.5 |
| AquaGrow P1 (original) | 0.8/1.0/1.5 | 13.7 | 11.7 | 10.9 |
| AquaGrow P2 | 0.5/1.0/2.0 | 14.1 | 10.7 | 14.1 |
| AquaGrow P3 | 0.5/1.0/3.0 | 14.3 | 10.2 | 16.7 |
| AquaGrow P4 | 0.2/1.0/4.0 | 14.8 | 8.1 | 19.7 |

**Finding:** With the original mild weights, AquaGrow's advantage on Zone A is small (10.9% vs 8.5% for Fair-share). With a wider, deliberately more aggressive weight spread, a **real trade-off emerges**: Zone A's satisfaction climbs from 8.5% (Fair-share) to 19.7% (P4), while the least-satisfied zone drops from 12.8% to 8.1%. Overall satisfaction barely moves (13.8% to 14.8%). The original weights genuinely weren't strong enough to move the prioritized zone much. Standard deviations are in `priority_sensitivity_results.csv`.

## Experiment 3 — Rainfall Probability & Reserve Strategy

**Question:** Given a simulated rain signal, what reserve fraction performs best?

**Honesty note on the signal:** the signal is an independent draw at the same probability as the rain itself. It carries no information about tomorrow and its predictive skill is zero. This experiment therefore tests how a reserve rule behaves when the signal is worthless — a lower bound on what rain-awareness can do, not a test of forecast skill.

**Honesty note on the regimes:** 0.20 is Madurai's observed rain-day frequency (74 days a year). 0.50 and 0.80 are hypothetical wetter regimes, used to see whether the answer changes with rain frequency. Implied annual totals are about 912 mm, 2,283 mm and 3,652 mm respectively.

Tested at 40L tank, 40 scenarios per combination.

| Rain Probability | Best Reserve | Satisfaction at Best Reserve |
|---|---|---|
| 20% (Madurai) | 0% | 17.1% |
| 50% | 0% | 60.6% |
| 80% | 0% | 94.6% |

*"Best reserve" here is defined as the reserve fraction that produces the highest mean demand satisfaction in this experiment — not a claim about optimality under any other objective (e.g. minimizing variance, or protecting against worst-case scenarios).

**Finding — the most important discovery in this project:** reserving water **never helps**, at any rain probability tested. Satisfaction *monotonically decreases* as reserve fraction increases, in every single case (at 50% rain probability: 60.6% satisfaction with 0% reserve, dropping to 49.4% with 50% reserve; unmet demand rises from 585 L to 815 L).

**Why this happens:** in this model a rain day delivers about 120 L on average (12.5 mm over 12 m² at 0.80 runoff), and often far more, into a 40 L tank. The tank is back at capacity after every rain day, so water held back today is not protecting against anything — it only withholds water from zones that need it now. Reserving cannot pay off under these conditions. This is a parameter effect tied to a 40 L tank, and the paper needs to say so: the honest claim is "a reserve never helps when the tank refills on every rain day", not "reserves are always wrong".

## Overall Conclusions

1. **Intelligent splitting matters enormously** — both Fair-share and AquaGrow vastly outperform fixed-threshold Baseline at every scarcity level tested (Experiment 1).
2. **Priority-weighting requires a strong enough signal to matter** — mild weights (0.8/1.0/1.5) show almost no benefit on the prioritized zone; aggressive weights (0.2/1.0/4.0) produce a real, quantifiable trade-off between prioritizing one zone and protecting the least-satisfied one (Experiment 2).
3. **The rain-reserve mechanism is counterproductive in the tested configuration** and should be redesigned or removed — reserving water provided no benefit under any tested condition (Experiment 3).

This is a genuinely defensible thesis: rather than claiming AquaGrow is simply "better," the project identifies *specifically when* priority-weighting helps (aggressive weight gaps under moderate scarcity) and *specifically where* the original design fails (the reserve mechanism), backed by 40 scenario-runs per condition rather than single seeded results.

## Files

- `allocation_algorithm.py` — `Zone` class and all three allocation strategies
- `rainfall.py` — rainfall generator calibrated to Madurai's observed record
- `experiment_1_scarcity_curve.py` — tank capacity sweep (10L–150L)
- `experiment_2_priority_sensitivity.py` — weight configuration sweep at fixed scarcity
- `experiment_3_rainfall_probability_reserve.py` — rain probability × reserve fraction sweep
- `scarcity_curve_results.csv`, `priority_sensitivity_results.csv`, `forecast_uncertainty_results.csv` — results from each experiment
- `index.html` — one-page summary of the project and results, opens in any browser
- `old-results/` — the results from before the 26 December fixes, kept for comparison

## How to Run

```bash
python3 rainfall.py                              # check the rainfall calibration
python3 experiment_1_scarcity_curve.py
python3 experiment_2_priority_sensitivity.py
python3 experiment_3_rainfall_probability_reserve.py
```

## Directions for Further Work

- Redesign the rain-reserve mechanism so it actually provides a benefit (e.g. conditioning the reserve on anticipated demand spikes, not simply "rain might come")
- Give the reserve experiment a signal that carries real predictive skill, instead of an independent coin flip
- Sweep tank size against rain-event size, to show where the reserve conclusion stops holding
- Extend the priority sensitivity test across multiple tank capacities, not just 40L
- Replace the exponential daily-depth model with the actual daily rainfall series for Madurai

## What I Practiced Building This

- Designing and running a proper sensitivity analysis instead of tuning parameters until a desired result appeared
- Catching my own units error by checking one zone-day by hand against the simulator's own soil model
- Calibrating a synthetic model against a published climate record instead of picking convenient numbers
- Discovering and honestly reporting a genuine design flaw (the counterproductive reserve mechanism) through systematic experimentation
- Producing a scarcity curve as the central evidence graph for a technical report
- Separating "when does X help" from "does X always win" as the actual research contribution
