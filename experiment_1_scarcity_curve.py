"""
AquaGrow, Experiment 1: Scarcity Curve
=======================================

Question: how does demand satisfaction change as tank capacity increases, for
each strategy? This produces the central "scarcity curve" graph for the report.

Four arms, tested from 10L to 150L:

  Baseline              fixed threshold, fixed dose, first come first served
  Fair-share            equal split among needy zones
  AquaGrow              priority-weighted split, no rain reserve
  AquaGrow + reserve    the same split, holding water back when rain is forecast

AquaGrow is split into two arms on purpose. Its allocation logic and its rain
reserve are separate mechanisms, and Experiment 3 shows the reserve costs water,
so measuring them together hides what the allocation logic is worth.

Every arm runs on the same 40 weather streams at a given capacity, and the
scenario start days are spread across the year, so each point on the curve is an
annual average rather than a January average.

Rainfall comes from rainfall.py, calibrated to the Madurai district record.
"""

import csv

from forecast import SeasonPersistenceForecast
from simulation import (
    N_SCENARIOS, SEED_BASE, run_scenario, start_days, summarise, paired_stats,
    weather_series, fresh_zones
)

TANK_CAPACITIES = [10, 20, 30, 40, 50, 60, 75, 100, 125, 150]
RESERVE_FRACTION = 0.30

ARMS = [
    ("Baseline", None),
    ("Fair-share", None),
    ("AquaGrow", None),
    ("AquaGrow + reserve", "forecast"),
]


def run_scarcity_curve():
    results = []
    starts = start_days()

    for tank_capacity in TANK_CAPACITIES:
        series_all = [
            weather_series(SEED_BASE + i, starts[i]) for i in range(N_SCENARIOS)
        ]
        by_arm = {}
        for arm_name, forecast_kind in ARMS:
            satisfactions = []
            for series in series_all:
                forecast = (SeasonPersistenceForecast() if forecast_kind else None)
                run = run_scenario(series, "AquaGrow" if arm_name.startswith("AquaGrow")
                                   else arm_name,
                                   tank_capacity, forecast, RESERVE_FRACTION)
                satisfactions.append(run["satisfaction"])
            by_arm[arm_name] = satisfactions

        baseline = by_arm["Baseline"]
        for arm_name, _ in ARMS:
            values = by_arm[arm_name]
            stats = summarise(values)
            paired = paired_stats([v - b for v, b in zip(values, baseline)])
            results.append({
                "tank_capacity": tank_capacity,
                "strategy": arm_name,
                "mean_satisfaction_pct": stats["mean"],
                "std_satisfaction_pct": stats["std"],
                "mean_diff_vs_baseline_pct": paired["mean_diff"],
                "std_diff_pct": paired["std_diff"],
                "t_stat_vs_baseline": paired["t"],
            })

    return results


if __name__ == "__main__":
    print(f"Running scarcity curve: {len(TANK_CAPACITIES)} tank capacities x "
          f"{len(ARMS)} strategies x {N_SCENARIOS} paired scenarios...")
    results = run_scarcity_curve()

    with open("scarcity_curve_results.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(results[0].keys()))
        writer.writeheader()
        writer.writerows(results)

    by_tank = {}
    for r in results:
        by_tank.setdefault(r["tank_capacity"], {})[r["strategy"]] = r

    print(f"\n{'Tank (L)':>8} " + " ".join(f"{name:>19}" for name, _ in ARMS))
    print("-" * 90)
    for tank in TANK_CAPACITIES:
        row = by_tank[tank]
        cells = [f"{row[name]['mean_satisfaction_pct']:>19}" for name, _ in ARMS]
        print(f"{tank:>8} " + " ".join(cells))

    print("\nPaired difference against Baseline (percentage points, with t statistic):")
    print(f"{'Tank (L)':>8} " + " ".join(f"{name:>19}" for name, _ in ARMS[1:]))
    print("-" * 70)
    for tank in TANK_CAPACITIES:
        row = by_tank[tank]
        cells = [f"{row[name]['mean_diff_vs_baseline_pct']:>12} (t={row[name]['t_stat_vs_baseline']:>4})"
                 for name, _ in ARMS[1:]]
        print(f"{tank:>8} " + " ".join(cells))
