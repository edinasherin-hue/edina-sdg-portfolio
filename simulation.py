"""
AquaGrow, Shared simulation harness
====================================

Every experiment runs the same day loop over the same three zones and the same
rainfall model. Keeping that loop in one place is deliberate: the previous
version of this project copied it into each experiment script, and the copies
drifted (Experiment 1 and 2 were still using a hardcoded 0.35 rain-signal
probability long after the rainfall model had been recalibrated to 0.20).

A scenario is 30 days in one of three irrigation zones, with a tank of a given
capacity. Scenarios are paired: the same seed and the same start day give the
same weather for every strategy, forecast and reserve setting, so differences
between arms are not weather noise.

Start days are spread evenly across the year (one every nine days), so a set of
40 scenarios is an average over a full year rather than an average over one
month. The previous version started every scenario on 1 January, the driest
month of the Madurai year.
"""

import random
import statistics
from typing import List

from allocation_algorithm import (
    MOISTURE_GAIN_PER_LITRE, Zone, baseline_allocate, fair_share_allocate,
    smart_allocate, evaluate
)
from rainfall import (DAYS_IN_YEAR, RainfallGenerator, month_of_day,
                      rain_day_probability)

SIMULATION_DAYS = 30
N_SCENARIOS = 40
SEED_BASE = 5000

# Seasons, used to split results by the time of year a scenario starts in.
SEASONS = {
    "dry (Jan-May)": (1, 2, 3, 4, 5),
    "southwest monsoon (Jun-Sep)": (6, 7, 8, 9),
    "northeast monsoon (Oct-Dec)": (10, 11, 12),
}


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


def start_days(n: int = N_SCENARIOS) -> List[int]:
    """Scenario start days, spread evenly over the year."""
    return [1 + int(round(i * DAYS_IN_YEAR / n)) for i in range(n)]


def weather_series(seed: int, start_day: int, days: int = SIMULATION_DAYS,
                   climate_scale: float = 1.0, k: float = None):
    """
    One scenario's weather: a list of (day of year, litres harvested, rained).

    Generated in advance so a forecast can be scored against the outcome it was
    predicting, and so the perfect-forecast ceiling can be computed.
    """
    kwargs = {} if k is None else {"k": k}
    gen = RainfallGenerator(random.Random(seed), climate_scale, **kwargs)
    series = []
    for d in range(days):
        day_of_year = ((start_day - 1 + d) % DAYS_IN_YEAR) + 1
        litres, rained = gen.next_day(day_of_year)
        series.append((day_of_year, litres, rained))
    return series


def season_of_series(series) -> str:
    """Season a scenario starts in."""
    month = month_of_day(series[0][0])
    for name, months in SEASONS.items():
        if month in months:
            return name
    return "unknown"


def run_scenario(series, strategy: str, tank_capacity: float, forecast=None,
                 reserve_fraction: float = 0.0, zones_factory=fresh_zones) -> dict:
    """
    Run one 30-day scenario.

    strategy          "Baseline", "Fair-share" or "AquaGrow"
    forecast          a forecast object, or None for a strategy with no rain
                      awareness (the reserve then never fires)
    reserve_fraction  share of the tank held back when the forecast expects rain
    """
    tank = tank_capacity
    zones = zones_factory()
    day_metrics = []
    forecast_probs, outcomes, climatology = [], [], []
    trigger_days = 0
    trigger_days_with_rain = 0

    per_zone_required = {z.name: 0.0 for z in zones}
    per_zone_allocated = {z.name: 0.0 for z in zones}

    for i, (day_of_year, litres, rained) in enumerate(series):
        tomorrow_day_of_year = (series[i + 1][0] if i + 1 < len(series)
                                else (day_of_year % DAYS_IN_YEAR) + 1)
        actual_tomorrow = series[i + 1][2] if i + 1 < len(series) else False

        if forecast is not None:
            probability = forecast.probability(rained, tomorrow_day_of_year,
                                               actual_tomorrow)
            forecast_probs.append(probability)
            outcomes.append(1 if actual_tomorrow else 0)
            climatology.append(rain_day_probability(month_of_day(tomorrow_day_of_year)))
            rain_signal = probability >= 0.5
            if rain_signal:
                trigger_days += 1
                if actual_tomorrow:
                    trigger_days_with_rain += 1
        else:
            rain_signal = False

        tank = min(tank_capacity, tank + litres)
        dry_out_zones(zones)

        if strategy == "Baseline":
            decisions = baseline_allocate(zones, tank_litres=tank)
        elif strategy == "Fair-share":
            decisions = fair_share_allocate(zones, tank_litres=tank)
        elif strategy == "AquaGrow":
            decisions = smart_allocate(
                zones, tank_litres=tank,
                rain_signal_expected=rain_signal,
                rain_reserve_fraction=reserve_fraction,
            )
        else:
            raise ValueError(f"unknown strategy: {strategy}")

        used = sum(d.litres_allocated for d in decisions)
        tank -= used
        apply_irrigation(zones, decisions)

        for d in decisions:
            per_zone_required[d.zone] += d.required_litres
            per_zone_allocated[d.zone] += d.litres_allocated

        day_metrics.append(evaluate(decisions, zones))

    days = len(day_metrics)
    satisfaction = sum(m["demand_satisfaction_pct"] for m in day_metrics) / days
    fairness = sum(m["fairness_min_zone_satisfaction_pct"] for m in day_metrics) / days
    unmet = sum(m["unmet_demand_litres"] for m in day_metrics)

    zone_a = 100.0
    if per_zone_required["Zone A"] > 0.01:
        zone_a = min(100.0, per_zone_allocated["Zone A"] / per_zone_required["Zone A"] * 100)

    return {
        "satisfaction": satisfaction,
        "fairness": fairness,
        "unmet": unmet,
        "zone_a": zone_a,
        "forecast_probs": forecast_probs,
        "outcomes": outcomes,
        "climatology": climatology,
        "trigger_days": trigger_days,
        "trigger_days_with_rain": trigger_days_with_rain,
    }


def summarise(values) -> dict:
    """Mean and standard deviation, rounded for output."""
    if len(values) < 2:
        return {"mean": round(statistics.mean(values), 1), "std": 0.0}
    return {"mean": round(statistics.mean(values), 1),
            "std": round(statistics.stdev(values), 1)}


def paired_stats(differences) -> dict:
    """
    Mean paired difference and the t statistic for it.

    Because every arm sees the same weather, the paired difference is the right
    comparison: it removes the weather noise that dominates the spread between
    scenarios.
    """
    n = len(differences)
    mean = statistics.mean(differences)
    std = statistics.stdev(differences) if n > 1 else 0.0
    t = mean / (std / (n ** 0.5)) if std > 0 else 0.0
    return {"mean_diff": round(mean, 2), "std_diff": round(std, 2), "t": round(t, 2)}
