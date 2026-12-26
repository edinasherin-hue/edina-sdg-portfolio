"""
AquaGrow, Rainfall model (V2, 26 December 2026)
=================================================

The rainfall generator is calibrated to a real climate record, and it is shared
by all three experiments.

Reference
---------
Dharani, C., Maragatham, N., Geethalakshmi, V., Ramanathan, S. P. and
Kannan, B. (2023). "Crop Planning using Rainfall Variability and Probability
Analysis for Madurai District of Tamil Nadu." Indian Journal of Agricultural
Research 57(6): 740-747. https://doi.org/10.18805/IJARe.A-6030

From 40 years (1982-2021) of Madurai district rainfall (11 raingauges) the paper
reports a mean annual rainfall of 925.5 mm over 74 rainy days, and gives the
monthly breakdown used here:

  Table 4  mean monthly rainfall (mm), Jan to Dec
  Fig 5    mean monthly rainy days, reconciled to the paper's stated seasonal
           totals (southwest monsoon 34, northeast monsoon 25, annual 74)

Everything else is derived from those numbers:

  rain-day probability in month m    rainy days in m / days in m
  mean depth on a rainy day in m     monthly rainfall in m / rainy days in m

A rainy day is a day with at least 2.5 mm (the IMD definition the paper uses), so
depth is drawn from an exponential distribution conditioned to be at least
2.5 mm, rescaled so the monthly mean depth is unchanged. Many small events, a few
large ones, and nothing below the threshold that would not count as a rain day.

Wet and dry spells
------------------
Real rainfall clusters: a rainy day is more likely to be followed by another
rainy day than a dry day is. The previous version of this module drew every day
independently, which produced no spells at all, and no forecast could beat a
constant. Rain-day occurrence is now a two-state Markov chain.

The chain is parameterised by a persistence constant k, with

    P(rain tomorrow | dry today)  = k * p
    P(rain tomorrow | rain today) = 1 - k * (1 - p)

where p is the month's rain-day probability. This parameterisation has two
useful properties: the long-run rain-day frequency is exactly p for any k, so
the annual and monthly calibration is untouched; and k = 1 gives independent
days, the old model, exactly.

k = 0.6 is the default. It is a modelling choice, not a fitted constant: the
paper reports weekly (not daily) wet-spell statistics, and weekly aggregation
cannot separate daily persistence (see weekly_persistence_check below, which
shows all of k = 1.0, 0.8, 0.6 and 0.4 are consistent with the paper's weekly
numbers). Experiment 3 therefore sweeps k from 1.0 to 0.4 and reports the
result at every setting, so no conclusion rests on the choice of k.

Climate regimes
---------------
Experiment 3 also runs wetter climates. Those scale the rain-day probability by
a factor (capped at 0.90, since a day cannot rain more than every day) and keep
the depth distribution unchanged, so a wetter regime means more storms, not
bigger ones. The implied annual rainfall of each regime is printed by this
module and recorded in rainfall_calibration_results.csv.

The version this replaces used a 0.35 daily rain probability and a uniform
5-40 mm depth on rainy days, implying 2,874 mm a year (three times Madurai's
real rainfall) spread evenly through the year with no wet or dry spells.
"""

import random

# --- Calendar --------------------------------------------------------------
DAYS_IN_MONTH = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
DAYS_IN_YEAR = 365

# --- Calibration to Madurai district (Dharani et al., 2023) ----------------
# Table 4: mean monthly rainfall, mm
MONTHLY_RAINFALL_MM = (6.6, 7.3, 19.3, 41.4, 84.4, 47.0,
                       93.3, 120.1, 137.4, 176.0, 134.9, 57.8)
# Fig 5: mean monthly rainy days, reconciled to the paper's seasonal totals
MONTHLY_RAIN_DAYS = (1, 1, 2, 5, 6, 5, 9, 9, 11, 13, 8, 4)

ANNUAL_RAINFALL_MM = round(sum(MONTHLY_RAINFALL_MM), 1)   # 925.5 mm
RAIN_DAYS_PER_YEAR = sum(MONTHLY_RAIN_DAYS)        # 74 days

# --- Catchment -------------------------------------------------------------
CATCHMENT_AREA_M2 = 12.0
RUNOFF_COEFFICIENT = 0.80

# --- Model settings --------------------------------------------------------
PERSISTENCE_K = 0.6
MAX_RAIN_DAY_PROBABILITY = 0.90
RAIN_DAY_THRESHOLD_MM = 2.5


def month_of_day(day_of_year: int) -> int:
    """Month number (1-12) for a day of a non-leap year (1-365)."""
    d = ((day_of_year - 1) % DAYS_IN_YEAR) + 1
    for month, length in enumerate(DAYS_IN_MONTH, start=1):
        if d <= length:
            return month
        d -= length
    return 12


def rain_day_probability(month: int, climate_scale: float = 1.0) -> float:
    """Probability that a day in this month is a rainy day."""
    p = MONTHLY_RAIN_DAYS[month - 1] / DAYS_IN_MONTH[month - 1]
    return min(MAX_RAIN_DAY_PROBABILITY, p * climate_scale)


def mean_depth_mm(month: int) -> float:
    """Mean rainfall on a rainy day in this month, in mm."""
    return MONTHLY_RAINFALL_MM[month - 1] / MONTHLY_RAIN_DAYS[month - 1]


def transition_probabilities(month: int, k: float = PERSISTENCE_K,
                             climate_scale: float = 1.0):
    """
    (P(rain tomorrow | rain today), P(rain tomorrow | dry today)) for a month.

    k = 1 gives independent days; smaller k means stronger persistence.
    """
    p = rain_day_probability(month, climate_scale)
    p_wet_to_wet = 1.0 - k * (1.0 - p)
    p_dry_to_wet = k * p
    return p_wet_to_wet, p_dry_to_wet


def rain_day_depth_mm(rng: random.Random, month: int) -> float:
    """
    Rainfall depth on a rainy day, in mm.

    Exponential above the 2.5 mm rainy-day threshold, rescaled so the mean depth
    for the month stays at the value the record reports.
    """
    mean = mean_depth_mm(month)
    above = max(mean - RAIN_DAY_THRESHOLD_MM, 0.1)
    return RAIN_DAY_THRESHOLD_MM + rng.expovariate(1.0 / above)


class RainfallGenerator:
    """
    Day-by-day rainfall for one simulated site.

    The generator carries whether it rained yesterday, because that is what makes
    wet and dry spells possible (and what a forecast can use).
    """

    def __init__(self, rng: random.Random, climate_scale: float = 1.0,
                 k: float = PERSISTENCE_K, rained_yesterday: bool = False):
        self.rng = rng
        self.climate_scale = climate_scale
        self.k = k
        self.rained_yesterday = rained_yesterday

    def next_day(self, day_of_year: int):
        """
        Advance one day. Returns (harvestable litres, rained today).

        Litres are what the 12 m^2 roof at 0.80 runoff collects that day.
        """
        month = month_of_day(day_of_year)
        p_wet_to_wet, p_dry_to_wet = transition_probabilities(
            month, self.k, self.climate_scale)
        p = p_wet_to_wet if self.rained_yesterday else p_dry_to_wet
        rained = self.rng.random() < p
        self.rained_yesterday = rained
        if not rained:
            return 0.0, False
        depth_mm = rain_day_depth_mm(self.rng, month)
        return round(depth_mm * CATCHMENT_AREA_M2 * RUNOFF_COEFFICIENT, 1), True


def generate_rainfall_litres(rng: random.Random, day_of_year: int,
                             climate_scale: float = 1.0,
                             k: float = PERSISTENCE_K,
                             state: dict = None):
    """
    Convenience wrapper for one day of rainfall.

    `state` keeps the wet/dry memory between calls; pass the same dict each time.
    Prefer RainfallGenerator for anything longer than a single day.
    """
    if state is None:
        state = {}
    if "_generator" not in state or state.get("_climate_scale") != climate_scale \
            or state.get("_k") != k:
        state["_generator"] = RainfallGenerator(rng, climate_scale, k)
        state["_climate_scale"] = climate_scale
        state["_k"] = k
    return state["_generator"].next_day(day_of_year)


def implied_annual_rainfall_mm(climate_scale: float = 1.0) -> float:
    """
    Annual rainfall the calibration implies, in mm. Should come out at 925.5 for
    the recorded climate.
    """
    total = 0.0
    for month, length in enumerate(DAYS_IN_MONTH, start=1):
        total += length * rain_day_probability(month, climate_scale) * mean_depth_mm(month)
    return round(total, 1)


def simulated_annual_rainfall_mm(climate_scale: float = 1.0, years: int = 200,
                                 seed: int = 1) -> float:
    """Annual rainfall from the generator itself, averaged over simulated years."""
    rng = random.Random(seed)
    total = 0.0
    for _ in range(years):
        gen = RainfallGenerator(rng, climate_scale)
        total += sum(gen.next_day(d)[0] for d in range(1, DAYS_IN_YEAR + 1))
    litres_per_year = total / years
    return round(litres_per_year / (CATCHMENT_AREA_M2 * RUNOFF_COEFFICIENT), 1)


def weekly_persistence_check(k: float = PERSISTENCE_K, years: int = 100,
                             seed: int = 7, threshold_mm: float = 10.0,
                             first_week: int = 15, last_week: int = 48):
    """
    The paper's own weekly test (Table 5), applied to this model.

    Returns (probability a week gets >= 10 mm, probability it does given the
    previous week did), over IMD standard weeks 15-48 - the growing-season window
    the paper reports. Used only as a consistency check on the model.
    """
    rng = random.Random(seed)
    current_wet, previous_wet = [], []
    for _ in range(years):
        gen = RainfallGenerator(rng, k=k)
        daily = [gen.next_day(d)[0] for d in range(1, DAYS_IN_YEAR + 1)]
        weekly = [sum(daily[i * 7:(i + 1) * 7]) for i in range(52)]
        for w in range(first_week - 1, last_week):
            current_wet.append(weekly[w] >= threshold_mm)
            previous_wet.append(weekly[w - 1] >= threshold_mm)
    initial = 100.0 * sum(current_wet) / len(current_wet)
    pairs = [(p, c) for p, c in zip(previous_wet, current_wet) if p]
    conditional = 100.0 * sum(c for _, c in pairs) / len(pairs)
    return round(initial, 1), round(conditional, 1)


if __name__ == "__main__":
    import csv

    print(f"Calibrated to {ANNUAL_RAINFALL_MM} mm over {RAIN_DAYS_PER_YEAR} rainy days "
          f"(Madurai district, 1982-2021)")
    print(f"Persistence k = {PERSISTENCE_K} "
          f"(k = 1 would be independent days)\n")

    rows = []
    print(f"{'Month':<7} {'Record mm':>10} {'Model mm':>10} {'Record days':>12} "
          f"{'Model days':>11} {'Mean depth mm':>14} {'P(rain)':>9}")
    print("-" * 80)
    for month, length in enumerate(DAYS_IN_MONTH, start=1):
        p = rain_day_probability(month)
        model_mm = round(length * p * mean_depth_mm(month), 1)
        model_days = round(length * p, 1)
        rows.append({
            "month": month,
            "record_rainfall_mm": MONTHLY_RAINFALL_MM[month - 1],
            "model_rainfall_mm": model_mm,
            "record_rainy_days": MONTHLY_RAIN_DAYS[month - 1],
            "model_rainy_days": model_days,
            "mean_depth_on_rain_day_mm": round(mean_depth_mm(month), 1),
            "rain_day_probability": round(p, 4),
        })
        print(f"{month:<7} {MONTHLY_RAINFALL_MM[month-1]:>10} {model_mm:>10} "
              f"{MONTHLY_RAIN_DAYS[month-1]:>12} {model_days:>11} "
              f"{mean_depth_mm(month):>14.1f} {p:>9.4f}")

    print("-" * 80)
    print(f"{'Annual':<7} {ANNUAL_RAINFALL_MM:>10} "
          f"{sum(r['model_rainfall_mm'] for r in rows):>10} "
          f"{RAIN_DAYS_PER_YEAR:>12} "
          f"{sum(r['model_rainy_days'] for r in rows):>11}")

    print(f"\nSimulated annual rainfall, recorded climate: "
          f"{simulated_annual_rainfall_mm()} mm (record: {ANNUAL_RAINFALL_MM} mm)")

    print("\nWetter climates used in Experiment 3:")
    for label, scale in (("recorded", 1.0), ("2.5x rain-day frequency", 2.5),
                         ("4x rain-day frequency", 4.0)):
        print(f"  {label:<26} {implied_annual_rainfall_mm(scale):>7} mm/yr implied, "
              f"{simulated_annual_rainfall_mm(scale):>7} mm/yr simulated")

    print("\nWeekly wet-week check against the paper (Table 5, weeks 15-48, 10 mm):")
    print("  paper: 57.9% of weeks wet, 58.4% chance a wet week follows a wet week")
    for k in (1.0, 0.8, 0.6, 0.4):
        initial, conditional = weekly_persistence_check(k)
        print(f"  k = {k:<4} {initial:>6.1f}% of weeks wet, {conditional:>6.1f}% "
              f"chance a wet week follows a wet week")

    with open("rainfall_calibration_results.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    print("\nWrote rainfall_calibration_results.csv")
