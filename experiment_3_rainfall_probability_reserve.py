"""
AquaGrow, Experiment 3: Rain Forecast Quality & Reserve Strategy
=================================================================

Question: does rain-awareness help, and how much does the quality of the
forecast matter?

The previous version of this experiment gave the reserve rule a signal that was
an independent coin flip at the same probability as the rain. It carried no
information about tomorrow, so the experiment could only ever show that a
worthless signal is worth nothing. That is not a test of rain-awareness.

This version gives the reserve rule a forecast with real skill, and compares it
against the two ends of the scale:

  zero-skill coin flip     what the old version used. Knows the month, nothing
                           about the current spell.
  season + persistence     the forecast this experiment is about: the month's
                           rain-day probability, and the chance of rain after a
                           wet day versus after a dry day, both from the Madurai
                           record. The best a forecast can do from those inputs,
                           so an upper bound for statistical forecasting here.
  perfect (ceiling)        knows tomorrow's outcome. The absolute ceiling on
                           what any forecast could be worth.
  inverted (diagnostic)    the season+persistence forecast with its advice
                           reversed: reserve when rain is *unlikely*. Included to
                           separate a bad forecast from a trigger pointing the
                           wrong way.

Each arm is scored on the same weather it was used on, so the skill table and
the satisfaction table describe the same forecast.

Everything is paired: within a climate, every arm and every reserve fraction runs
on the identical weather stream, and the reported difference is the paired
difference against that stream's own no-reserve run.

Three climates are tested: Madurai's recorded rainfall, and two wetter ones that
scale the rain-day frequency (2.5x and 4x, capped at 90% per day). The depth on a
rainy day is unchanged, so a wetter climate means more storms, not bigger ones.

Two robustness sweeps follow the main grid: tank size, and the rainfall model's
persistence constant k (k = 1 is independent days, the old model).
"""

import csv
import random

from forecast import make_forecast, score_forecast
from simulation import (
    N_SCENARIOS, SEED_BASE, SEASONS, run_scenario, season_of_series,
    start_days, summarise, paired_stats, weather_series
)
from rainfall import PERSISTENCE_K, implied_annual_rainfall_mm

SIMULATION_DAYS = 30
TANK_CAPACITY = 40

CLIMATES = [
    ("Madurai (record)", 1.0),
    ("wetter", 2.5),
    ("much wetter", 4.0),
]
ARMS = ["zero-skill", "season+persistence", "perfect", "inverted"]
RESERVES = [0.0, 0.1, 0.2, 0.3, 0.4, 0.5]

# Robustness sweeps
SWEEP_TANKS = [40, 100, 200, 400]
SWEEP_PERSISTENCE = [1.0, 0.8, 0.6, 0.4]


def arm_forecast(arm, climate_scale, seed, k=None):
    kwargs = {} if k is None else {"k": k}
    return make_forecast(arm, random.Random(seed * 31 + 7), climate_scale, **kwargs)


def collect(series_all, arm, climate_scale, reserve, tank=TANK_CAPACITY, k=None):
    """Per-scenario results for one arm at one reserve fraction."""
    runs = []
    for i, series in enumerate(series_all):
        forecast = arm_forecast(arm, climate_scale, SEED_BASE + i, k)
        run = run_scenario(series, "AquaGrow", tank, forecast, reserve)
        run["season"] = season_of_series(series)
        runs.append(run)
    return runs


def main_grid():
    starts = start_days()
    main_rows, skill_rows, season_rows = [], [], []

    for climate_label, scale in CLIMATES:
        series_all = [
            weather_series(SEED_BASE + i, starts[i], SIMULATION_DAYS, scale)
            for i in range(N_SCENARIOS)
        ]
        by_arm = {arm: {res: collect(series_all, arm, scale, res)
                        for res in RESERVES}
                  for arm in ARMS}

        for arm in ARMS:
            reference = [r["satisfaction"] for r in by_arm[arm][RESERVES[0]]]
            for reserve in RESERVES:
                runs = by_arm[arm][reserve]
                stats = summarise([r["satisfaction"] for r in runs])
                paired = paired_stats([r["satisfaction"] - ref
                                       for r, ref in zip(runs, reference)])
                main_rows.append({
                    "climate": climate_label,
                    "climate_annual_rainfall_mm": implied_annual_rainfall_mm(scale),
                    "forecast": arm,
                    "reserve_fraction": reserve,
                    "n_scenarios": len(runs),
                    "mean_satisfaction_pct": stats["mean"],
                    "std_satisfaction_pct": stats["std"],
                    "mean_unmet_demand_litres": round(
                        sum(r["unmet"] for r in runs) / len(runs), 1),
                    "mean_diff_vs_no_reserve_pct": paired["mean_diff"],
                    "std_diff_pct": paired["std_diff"],
                    "t_stat_vs_no_reserve": paired["t"],
                })

            # Forecast skill, on the same weather the reserve rule used
            runs = by_arm[arm][RESERVES[0]]
            probs, outcomes, clim = [], [], []
            for r in runs:
                probs += r["forecast_probs"]
                outcomes += r["outcomes"]
                clim += r["climatology"]
            skill = score_forecast(probs, outcomes, clim)
            total_days = sum(len(r["outcomes"]) for r in runs)
            trigger_days = sum(r["trigger_days"] for r in runs)
            trigger_rain = sum(r["trigger_days_with_rain"] for r in runs)
            skill_rows.append({
                "climate": climate_label, "forecast": arm, **skill,
                "reserve_trigger_days_pct": round(100 * trigger_days / total_days, 1),
                "trigger_days_followed_by_rain_pct":
                    round(100 * trigger_rain / trigger_days, 1) if trigger_days else None,
            })

        # Season split, for the recorded climate only
        if scale == 1.0:
            for arm in ("zero-skill", "season+persistence"):
                reference = {r["season"]: r["satisfaction"]
                             for r in by_arm[arm][RESERVES[0]]}
                for season in list(SEASONS) + ["all"]:
                    for reserve in RESERVES:
                        runs = by_arm[arm][reserve]
                        if season == "all":
                            selected = runs
                            ref_values = [r["satisfaction"] for r in by_arm[arm][RESERVES[0]]]
                        else:
                            selected = [r for r in runs if r["season"] == season]
                            ref_values = [r["satisfaction"] for r in by_arm[arm][RESERVES[0]]
                                          if r["season"] == season]
                        if not selected:
                            continue
                        stats = summarise([r["satisfaction"] for r in selected])
                        paired = paired_stats([r["satisfaction"] - ref
                                               for r, ref in zip(selected, ref_values)])
                        season_rows.append({
                            "forecast": arm,
                            "season": season,
                            "n_scenarios": len(selected),
                            "reserve_fraction": reserve,
                            "mean_satisfaction_pct": stats["mean"],
                            "std_satisfaction_pct": stats["std"],
                            "mean_diff_vs_no_reserve_pct": paired["mean_diff"],
                            "t_stat_vs_no_reserve": paired["t"],
                        })

    return main_rows, skill_rows, season_rows


def robustness_rows():
    starts = start_days()
    rows = []

    # (a) Tank size: does a bigger tank, which does not overflow on every rain
    # day, make reserving pay?
    series_all = [weather_series(SEED_BASE + i, starts[i], SIMULATION_DAYS, 1.0)
                  for i in range(N_SCENARIOS)]
    for tank in SWEEP_TANKS:
        reference = None
        for reserve in RESERVES:
            runs = collect(series_all, "season+persistence", 1.0, reserve, tank=tank)
            satisfactions = [r["satisfaction"] for r in runs]
            if reference is None:
                reference = satisfactions
            stats = summarise(satisfactions)
            paired = paired_stats([s - ref for s, ref in zip(satisfactions, reference)])
            rows.append({
                "sweep": "tank_size",
                "setting": f"{tank}L tank",
                "forecast": "season+persistence",
                "reserve_fraction": reserve,
                "mean_satisfaction_pct": stats["mean"],
                "mean_diff_vs_no_reserve_pct": paired["mean_diff"],
                "t_stat_vs_no_reserve": paired["t"],
            })

    # (b) Persistence: does the reserve conclusion depend on how clustered the
    # rain is?
    for k in SWEEP_PERSISTENCE:
        series_k = [weather_series(SEED_BASE + i, starts[i], SIMULATION_DAYS, 1.0, k=k)
                    for i in range(N_SCENARIOS)]
        for arm in ("zero-skill", "season+persistence"):
            reference = None
            for reserve in (0.0, 0.2, 0.4):
                runs = collect(series_k, arm, 1.0, reserve, k=k)
                satisfactions = [r["satisfaction"] for r in runs]
                if reference is None:
                    reference = satisfactions
                stats = summarise(satisfactions)
                paired = paired_stats([s - ref for s, ref in zip(satisfactions, reference)])
                rows.append({
                    "sweep": "persistence",
                    "setting": f"k={k}",
                    "forecast": arm,
                    "reserve_fraction": reserve,
                    "mean_satisfaction_pct": stats["mean"],
                    "mean_diff_vs_no_reserve_pct": paired["mean_diff"],
                    "t_stat_vs_no_reserve": paired["t"],
                })

    return rows


if __name__ == "__main__":
    print(f"Running forecast experiment: {len(CLIMATES)} climates x {len(ARMS)} forecasts x "
          f"{len(RESERVES)} reserve fractions x {N_SCENARIOS} paired scenarios...")
    main_rows, skill_rows, season_rows = main_grid()

    with open("forecast_uncertainty_results.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(main_rows[0].keys()))
        writer.writeheader()
        writer.writerows(main_rows)

    with open("forecast_skill_results.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(skill_rows[0].keys()))
        writer.writeheader()
        writer.writerows(skill_rows)

    with open("reserve_by_season_results.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(season_rows[0].keys()))
        writer.writeheader()
        writer.writerows(season_rows)

    print("\nForecast skill on the weather each arm was used on:")
    print(f"{'Climate':<18} {'Forecast':<22} {'Rain days':>10} {'Accuracy':>9} "
          f"{'Hit rate':>9} {'False alarm':>12} {'Skill':>7}")
    print("-" * 95)
    for r in skill_rows:
        print(f"{r['climate']:<18} {r['forecast']:<22} {r['rain_day_rate_pct']:>9}% "
              f"{r['forecast_accuracy_pct']:>8}% {str(r['hit_rate_pct']):>9} "
              f"{str(r['false_alarm_rate_pct']):>12} {r['brier_skill_score']:>7}")

    print("\nMean demand satisfaction % by reserve fraction:")
    for climate_label, _ in CLIMATES:
        print(f"\n  {climate_label}")
        header = " ".join(f"{r:>7.0%}" for r in RESERVES)
        print(f"    {'forecast':<22} {header}")
        for arm in ARMS:
            row = [r for r in main_rows if r["climate"] == climate_label
                   and r["forecast"] == arm]
            cells = " ".join(f"{r['mean_satisfaction_pct']:>7}" for r in row)
            print(f"    {arm:<22} {cells}")

    print("\nPaired change vs no reserve, season+persistence forecast (percentage points):")
    for climate_label, _ in CLIMATES:
        row = [r for r in main_rows if r["climate"] == climate_label
               and r["forecast"] == "season+persistence"]
        cells = " ".join(f"{r['mean_diff_vs_no_reserve_pct']:>7}" for r in row)
        print(f"  {climate_label:<18} {cells}")

    print("\nRobustness sweeps...")
    sweeps = robustness_rows()
    with open("reserve_robustness_results.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(sweeps[0].keys()))
        writer.writeheader()
        writer.writerows(sweeps)

    print("\n  Tank size (season+persistence forecast, Madurai rainfall):")
    print(f"    {'tank':<10} " + " ".join(f"{r:>7.0%}" for r in RESERVES))
    for tank in SWEEP_TANKS:
        row = [r for r in sweeps if r["sweep"] == "tank_size"
               and r["setting"] == f"{tank}L tank"]
        print(f"    {str(tank)+'L':<10} "
              + " ".join(f"{r['mean_satisfaction_pct']:>7}" for r in row))

    print("\n  Persistence k (Madurai rainfall, reserves 0 / 20% / 40%):")
    for k in SWEEP_PERSISTENCE:
        for arm in ("zero-skill", "season+persistence"):
            row = [r for r in sweeps if r["sweep"] == "persistence"
                   and r["setting"] == f"k={k}" and r["forecast"] == arm]
            cells = " ".join(f"{r['mean_satisfaction_pct']:>7}" for r in row)
            print(f"    k={k:<4} {arm:<22} {cells}")

    print("\nWrote forecast_uncertainty_results.csv, forecast_skill_results.csv, "
          "reserve_by_season_results.csv, reserve_robustness_results.csv")
