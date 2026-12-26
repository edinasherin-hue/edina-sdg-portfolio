"""
AquaGrow — Rainfall model
=========================

The rainfall generator is calibrated to a real climate record instead of to
arbitrary numbers, and it is shared by all three experiments.

Reference
---------
Dharani, C., Maragatham, N., Geethalakshmi, V., Ramanathan, S. P. and
Kannan, B. (2023). "Crop Planning using Rainfall Variability and Probability
Analysis for Madurai District of Tamil Nadu." Indian Journal of Agricultural
Research 57(6): 740-747. https://doi.org/10.18805/IJARe.A-6030

From 40 years (1982-2021) of Madurai district rainfall the paper reports:

  mean annual rainfall        925.5 mm
  mean rainy days per year     74

This module derives everything else from those two numbers:

  rain-day probability       74 / 365  = 0.2027 per day
  mean depth on a rainy day  925.5 / 74 = 12.5 mm

Depth on a rainy day is drawn from an exponential distribution with that mean,
the standard simple model for daily rainfall: many small events, a few large
ones. The implied annual total is 925.5 mm by construction, and
implied_annual_rainfall_mm() checks it.

The previous version of this model used a 0.35 daily rain probability and a
uniform 5-40 mm depth on rainy days, which implies 2,874 mm a year - more than
three times Madurai's real rainfall.
"""

import random

# --- Calibration to Madurai district (Dharani et al., 2023) -----------------
ANNUAL_RAINFALL_MM = 925.5
RAIN_DAYS_PER_YEAR = 74.0
RAIN_DAY_PROBABILITY = RAIN_DAYS_PER_YEAR / 365.0            # 0.2027
MEAN_DEPTH_ON_RAIN_DAY_MM = ANNUAL_RAINFALL_MM / RAIN_DAYS_PER_YEAR   # 12.5

# --- Catchment -------------------------------------------------------------
CATCHMENT_AREA_M2 = 12.0
RUNOFF_COEFFICIENT = 0.80


def rain_day_depth_mm(rng: random.Random) -> float:
    """Rainfall depth on a rainy day, in mm (exponential, observed mean)."""
    return rng.expovariate(1.0 / MEAN_DEPTH_ON_RAIN_DAY_MM)


def generate_rainfall_litres(rng: random.Random,
                             rain_day_probability: float = RAIN_DAY_PROBABILITY) -> float:
    """Harvestable litres collected on one day."""
    if rng.random() >= rain_day_probability:
        return 0.0
    depth_mm = rain_day_depth_mm(rng)
    return round(depth_mm * CATCHMENT_AREA_M2 * RUNOFF_COEFFICIENT, 1)


def implied_annual_rainfall_mm(rain_day_probability: float = RAIN_DAY_PROBABILITY,
                               days: int = 200000, seed: int = 1) -> float:
    """Annual rainfall the model implies, in mm. Should come out at 925.5."""
    rng = random.Random(seed)
    total_mm = 0.0
    for _ in range(days):
        if rng.random() < rain_day_probability:
            total_mm += rain_day_depth_mm(rng)
    return round(total_mm / days * 365.0, 1)


if __name__ == "__main__":
    print(f"Calibrated to {ANNUAL_RAINFALL_MM} mm over {RAIN_DAYS_PER_YEAR:.0f} rainy days "
          f"(Madurai district, 1982-2021)")
    print(f"Rain-day probability: {RAIN_DAY_PROBABILITY:.4f} per day")
    print(f"Mean depth on a rainy day: {MEAN_DEPTH_ON_RAIN_DAY_MM:.1f} mm")
    print(f"Model's implied annual rainfall: {implied_annual_rainfall_mm()} mm")
