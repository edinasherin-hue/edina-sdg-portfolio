"""
AquaGrow — Experiment 3: Rainfall Probability & Reserve Strategy
====================================================================

Question: given a rain signal that is right with probability p, what reserve
fraction performs best?

Honesty about the signal: the signal is an independent draw at the same
probability as the rain itself. It is not a forecast — it carries no
information about tomorrow, and its predictive skill is zero. This experiment
therefore tests how a reserve rule behaves when the signal is worthless, which
is a lower bound on what rain-awareness can do, not a test of forecast skill.

Honesty about the rain regimes: the three probabilities below are hypothetical
daily rain-day frequencies. Only 0.20 matches Madurai's observed frequency
(74 rainy days a year, Dharani et al. 2023); 0.50 and 0.80 are wetter regimes
used to see whether the answer changes with rain frequency.

Depth on a rainy day comes from rainfall.py (exponential, 12.5 mm mean), so the
implied annual totals are about 912 mm at p=0.20, 2,283 mm at p=0.50 and
3,652 mm at p=0.80.
"""

import random
import statistics
import csv
from typing import List

from allocation_algorithm import MOISTURE_GAIN_PER_LITRE, Zone, smart_allocate, evaluate
from rainfall import generate_rainfall_litres

SIMULATION_DAYS = 30
N_SCENARIOS = 40
TEST_TANK_CAPACITY = 40  # moderate scarcity, matches Experiment 2

RAIN_PROBABILITIES = [0.20, 0.50, 0.80]
RESERVE_FRACTIONS = [0.0, 0.10, 0.20, 0.30, 0.40, 0.50]


def fresh_zones() -> List[Zone]:
    return [
        Zone(name="Zone A", crop="Tomatoes", soil_moisture_pct=45, target_moisture_pct=60,
             priority_weight=1.5, max_capacity_litres=60),
        Zone(name="Zone B", crop="Herbs", soil_moisture_pct=50, target_moisture_pct=55,
             priority_weight=1.0, max_capacity_litres=40),
        Zone(name="Zone C", crop="Succulents", soil_moisture_pct=52, target_moisture_pct=50,
             priority_weight=0.8, max_capacity_litres=20),
    ]


def dry_out_zones(zones, evaporation_rate=4.0):
    for z in zones:
        z.soil_moisture_pct = max(5.0, z.soil_moisture_pct - evaporation_rate)


def apply_irrigation(zones, decisions, moisture_gain_per_litre=MOISTURE_GAIN_PER_LITRE):
    decision_map = {d.zone: d.litres_allocated for d in decisions}
    for z in zones:
        litres = decision_map.get(z.name, 0.0)
        z.soil_moisture_pct = min(100.0, z.soil_moisture_pct + litres * moisture_gain_per_litre)


def run_one_scenario(rain_probability, reserve_fraction, seed):
    rng = random.Random(seed)
    tank = TEST_TANK_CAPACITY
    zones = fresh_zones()
    day_metrics = []

    for day in range(1, SIMULATION_DAYS + 1):
        harvestable = generate_rainfall_litres(rng, rain_probability)
        # Independent draw at the same probability: no predictive skill (see docstring)
        rain_signal_next_day = rng.random() < rain_probability
        tank = min(TEST_TANK_CAPACITY, tank + harvestable)
        dry_out_zones(zones)

        decisions = smart_allocate(
            zones, tank_litres=tank,
            rain_signal_expected=rain_signal_next_day,
            rain_reserve_fraction=reserve_fraction,
        )
        used = sum(d.litres_allocated for d in decisions)
        tank -= used
        apply_irrigation(zones, decisions)
        day_metrics.append(evaluate(decisions, zones))

    avg_satisfaction = sum(m["demand_satisfaction_pct"] for m in day_metrics) / len(day_metrics)
    avg_unmet = sum(m["unmet_demand_litres"] for m in day_metrics)
    return avg_satisfaction, avg_unmet


def run_forecast_uncertainty_experiment():
    results = []
    for rain_prob in RAIN_PROBABILITIES:
        for reserve in RESERVE_FRACTIONS:
            satisfactions, unmets = [], []
            for i in range(N_SCENARIOS):
                s, u = run_one_scenario(rain_prob, reserve, seed=int(rain_prob * 1000) + i)
                satisfactions.append(s)
                unmets.append(u)
            results.append({
                "rain_probability": rain_prob,
                "reserve_fraction": reserve,
                "mean_satisfaction_pct": round(statistics.mean(satisfactions), 1),
                "std_satisfaction_pct": round(statistics.stdev(satisfactions), 1),
                "mean_unmet_demand_litres": round(statistics.mean(unmets), 1),
            })
    return results


def find_best_reserve_per_probability(results):
    best = {}
    for r in results:
        p = r["rain_probability"]
        if p not in best or r["mean_satisfaction_pct"] > best[p]["mean_satisfaction_pct"]:
            best[p] = r
    return best


if __name__ == "__main__":
    print(f"Running forecast uncertainty: {len(RAIN_PROBABILITIES)} rain probabilities x "
          f"{len(RESERVE_FRACTIONS)} reserve fractions x {N_SCENARIOS} scenarios...")
    results = run_forecast_uncertainty_experiment()

    with open("forecast_uncertainty_results.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=results[0].keys())
        writer.writeheader()
        writer.writerows(results)

    print(f"\n{'Rain Prob':<11} {'Reserve %':<11} {'Satisfaction %':>15} {'Unmet Demand (L)':>18}")
    print("-" * 60)
    for r in results:
        print(f"{r['rain_probability']:<11} {r['reserve_fraction']:<11} "
              f"{r['mean_satisfaction_pct']:>15} {r['mean_unmet_demand_litres']:>18}")

    best = find_best_reserve_per_probability(results)
    print("\nBest reserve fraction per rain probability:")
    for p, r in sorted(best.items()):
        print(f"  Rain probability {p}: best reserve = {r['reserve_fraction']} "
              f"(satisfaction {r['mean_satisfaction_pct']}%)")
