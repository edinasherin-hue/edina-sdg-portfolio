"""
AquaGrow, Experiment 2: Priority Sensitivity
=============================================

Question: does AquaGrow's priority weighting actually help Zone A (the
highest-priority zone) when the weight gap between zones is made much larger?

IMPORTANT: the weight configurations are fixed before the experiment runs, not
tuned until AquaGrow "wins". Every configuration is reported, including the ones
that show no benefit.

The rain reserve is switched off here. It is a separate mechanism from the
weighting, it costs water (Experiment 3), and leaving it on would depress every
AquaGrow arm and blur the comparison this experiment is about. Experiment 3 is
where the reserve is tested.

Every arm runs on the same 40 weather streams, so the comparison is paired, and
scenario start days are spread across the year.
"""

import csv

from allocation_algorithm import Zone
from simulation import (
    N_SCENARIOS, SEED_BASE, run_scenario, start_days, summarise, paired_stats,
    weather_series
)

TEST_TANK_CAPACITY = 40  # moderate scarcity, the steep part of the scarcity curve

WEIGHT_CONFIGS = {
    "P1 (0.8/1.0/1.5)": (0.8, 1.0, 1.5),
    "P2 (0.5/1.0/2.0)": (0.5, 1.0, 2.0),
    "P3 (0.5/1.0/3.0)": (0.5, 1.0, 3.0),
    "P4 (0.2/1.0/4.0)": (0.2, 1.0, 4.0),
}


def make_zones(weight_c, weight_b, weight_a):
    return lambda: [
        Zone(name="Zone A", crop="Tomatoes", soil_moisture_pct=45, target_moisture_pct=60,
             priority_weight=weight_a, max_capacity_litres=60),
        Zone(name="Zone B", crop="Herbs", soil_moisture_pct=50, target_moisture_pct=55,
             priority_weight=weight_b, max_capacity_litres=40),
        Zone(name="Zone C", crop="Succulents", soil_moisture_pct=52, target_moisture_pct=50,
             priority_weight=weight_c, max_capacity_litres=20),
    ]


def run_priority_sensitivity():
    starts = start_days()
    series_all = [weather_series(SEED_BASE + i, starts[i]) for i in range(N_SCENARIOS)]

    arms = [("Fair-share (no priority)", "Fair-share", make_zones(0.8, 1.0, 1.5))]
    for name, (wc, wb, wa) in WEIGHT_CONFIGS.items():
        arms.append((f"AquaGrow {name}", "AquaGrow", make_zones(wc, wb, wa)))

    collected = {}
    for label, strategy, zones_factory in arms:
        collected[label] = [
            run_scenario(series, strategy, TEST_TANK_CAPACITY,
                         zones_factory=zones_factory)
            for series in series_all
        ]

    reference = collected["Fair-share (no priority)"]
    results = []
    for label, _, _ in arms:
        runs = collected[label]
        satisfaction = summarise([r["satisfaction"] for r in runs])
        fairness = summarise([r["fairness"] for r in runs])
        zone_a = summarise([r["zone_a"] for r in runs])
        zone_a_paired = paired_stats([r["zone_a"] - b["zone_a"]
                                      for r, b in zip(runs, reference)])
        weights = label.split("(")[-1].rstrip(")").replace("/", " / ") \
            if "(" in label else ", "
        results.append({
            "config": label,
            "weights_C_B_A": weights,
            "mean_satisfaction_pct": satisfaction["mean"],
            "std_satisfaction_pct": satisfaction["std"],
            "mean_fairness_pct": fairness["mean"],
            "std_fairness_pct": fairness["std"],
            "mean_zone_A_satisfaction_pct": zone_a["mean"],
            "std_zone_A_satisfaction_pct": zone_a["std"],
            "zone_A_diff_vs_fair_share_pct": zone_a_paired["mean_diff"],
            "zone_A_t_stat": zone_a_paired["t"],
        })
    return results


if __name__ == "__main__":
    print(f"Running priority sensitivity at {TEST_TANK_CAPACITY}L tank, "
          f"{N_SCENARIOS} paired scenarios per configuration, reserve off...")
    results = run_priority_sensitivity()

    with open("priority_sensitivity_results.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(results[0].keys()))
        writer.writeheader()
        writer.writerows(results)

    print(f"\n{'Configuration':<30} {'Weights (C/B/A)':<16} {'Sat. %':>8} "
          f"{'Fair. %':>8} {'Zone A %':>9} {'A vs FS':>9} {'t':>7}")
    print("-" * 95)
    for r in results:
        print(f"{r['config']:<30} {r['weights_C_B_A']:<16} "
              f"{r['mean_satisfaction_pct']:>8} {r['mean_fairness_pct']:>8} "
              f"{r['mean_zone_A_satisfaction_pct']:>9} "
              f"{r['zone_A_diff_vs_fair_share_pct']:>9} {r['zone_A_t_stat']:>7}")
