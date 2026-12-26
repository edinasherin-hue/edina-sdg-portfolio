"""
AquaGrow, Rain forecast models
===============================

Experiment 3 asks what a reserve rule is worth when it is given a rain forecast.
That question is only meaningful if the forecast is defined, so this module
defines the forecasts the experiments can use, and scores them.

Four forecasts, all of which answer one question: "will it rain tomorrow?"

  ZeroSkillForecast     a coin flip at the month's rain-day probability. This is
                        what the previous version of Experiment 3 used. It knows
                        the season and nothing else about the current weather, so
                        it carries no information about tomorrow.
  SeasonPersistenceForecast
                        the probability implied by the Madurai record: the month
                        (Oct rains, Feb does not) and whether it rained today
                        (wet and dry spells). This is the best a forecast can do
                        with only those two inputs, so it is an upper bound for
                        statistical forecasting in this model.
  PerfectForecast       knows tomorrow's outcome exactly. Not achievable in
                        practice; included as the ceiling on what any forecast
                        could be worth.
  InvertedForecast      the season+persistence forecast with its advice reversed:
                        it reserves when rain is unlikely. A diagnostic, not a
                        plausible design - it tests whether the reserve rule's
                        problem is the quality of the forecast or the direction
                        of its trigger.

A forecast is used in one of two ways. Experiments pass its probability through
`expects_rain` (>= 50%) to decide whether to hold water back; the score functions
below measure how good the forecast was on the same weather it was used on.
"""

import random

from rainfall import (month_of_day, rain_day_probability,
                      transition_probabilities, PERSISTENCE_K)


DECISION_THRESHOLD = 0.5


class Forecast:
    """Base class: a probability that it rains tomorrow."""

    label = "forecast"

    def probability(self, rained_today: bool, tomorrow_day_of_year: int,
                    actual_tomorrow: bool = None) -> float:
        raise NotImplementedError

    def expects_rain(self, rained_today: bool, tomorrow_day_of_year: int,
                     actual_tomorrow: bool = None) -> bool:
        return self.probability(rained_today, tomorrow_day_of_year,
                                actual_tomorrow) >= DECISION_THRESHOLD


class ZeroSkillForecast(Forecast):
    """
    A coin flip at the month's rain-day probability.

    It knows what month it is - that is a real (if weak) input - but it has no
    information about tomorrow's weather beyond the seasonal base rate, so it
    cannot tell a wet spell from a dry one.
    """

    label = "zero-skill coin flip"

    def __init__(self, rng: random.Random, climate_scale: float = 1.0):
        self.rng = rng
        self.climate_scale = climate_scale

    def probability(self, rained_today, tomorrow_day_of_year, actual_tomorrow=None):
        p = rain_day_probability(month_of_day(tomorrow_day_of_year), self.climate_scale)
        return 1.0 if self.rng.random() < p else 0.0


class SeasonPersistenceForecast(Forecast):
    """
    The forecast this experiment is about: season plus wet/dry spell.

    It uses the rain-day statistics of the Madurai record - the month's
    probability, and the chance of rain after a wet day versus after a dry day -
    to say how likely tomorrow's rain is. It knows yesterday's weather and the
    season, and nothing else.
    """

    label = "season + persistence"

    def __init__(self, climate_scale: float = 1.0, k: float = PERSISTENCE_K):
        self.climate_scale = climate_scale
        self.k = k

    def probability(self, rained_today, tomorrow_day_of_year, actual_tomorrow=None):
        month = month_of_day(tomorrow_day_of_year)
        p_wet_to_wet, p_dry_to_wet = transition_probabilities(
            month, self.k, self.climate_scale)
        return p_wet_to_wet if rained_today else p_dry_to_wet


class PerfectForecast(Forecast):
    """Knows tomorrow's outcome. The ceiling, not a real system."""

    label = "perfect (ceiling)"

    def probability(self, rained_today, tomorrow_day_of_year, actual_tomorrow=None):
        return 1.0 if actual_tomorrow else 0.0


class InvertedForecast(Forecast):
    """
    The season+persistence forecast, reversed.

    Holds water back when rain is *unlikely*. Included to separate two possible
    reasons a reserve rule fails: a bad forecast, or a trigger pointing the wrong
    way.
    """

    label = "inverted (diagnostic)"

    def __init__(self, climate_scale: float = 1.0, k: float = PERSISTENCE_K):
        self.base = SeasonPersistenceForecast(climate_scale, k)

    def probability(self, rained_today, tomorrow_day_of_year, actual_tomorrow=None):
        return 1.0 - self.base.probability(rained_today, tomorrow_day_of_year)


def make_forecast(name: str, rng: random.Random = None, climate_scale: float = 1.0,
                  k: float = PERSISTENCE_K) -> Forecast:
    """Build a forecast by name."""
    if name == "zero-skill":
        return ZeroSkillForecast(rng if rng is not None else random.Random(0),
                                 climate_scale)
    if name == "season+persistence":
        return SeasonPersistenceForecast(climate_scale, k)
    if name == "perfect":
        return PerfectForecast()
    if name == "inverted":
        return InvertedForecast(climate_scale, k)
    raise ValueError(f"unknown forecast: {name}")


def score_forecast(probabilities, outcomes, climatology=None) -> dict:
    """
    Score a list of forecasts against what actually happened.

    probabilities, outcomes and climatology are equal-length sequences; each
    entry is one day's forecast, the outcome that day, and the base rate a
    forecast-free operator would have used.
    """
    n = len(outcomes)
    if n == 0:
        return {}
    brier = sum((p - y) ** 2 for p, y in zip(probabilities, outcomes)) / n
    base_rate = sum(outcomes) / n
    hits = sum(1 for p, y in zip(probabilities, outcomes)
               if p >= DECISION_THRESHOLD and y == 1)
    false_alarms = sum(1 for p, y in zip(probabilities, outcomes)
                       if p >= DECISION_THRESHOLD and y == 0)
    misses = sum(1 for p, y in zip(probabilities, outcomes)
                 if p < DECISION_THRESHOLD and y == 1)
    correct_negatives = sum(1 for p, y in zip(probabilities, outcomes)
                            if p < DECISION_THRESHOLD and y == 0)

    result = {
        "n_days": n,
        "rain_day_rate_pct": round(100 * base_rate, 1),
        "forecast_accuracy_pct": round(100 * (hits + correct_negatives) / n, 1),
        "hit_rate_pct": round(100 * hits / (hits + misses), 1) if (hits + misses) else None,
        "false_alarm_rate_pct": round(100 * false_alarms / (false_alarms + correct_negatives), 1)
        if (false_alarms + correct_negatives) else None,
        "brier_score": round(brier, 4),
    }

    if climatology is not None:
        brier_clim = sum((c - y) ** 2 for c, y in zip(climatology, outcomes)) / n
        result["brier_climatology"] = round(brier_clim, 4)
        result["brier_skill_score"] = round(1 - brier / brier_clim, 3) if brier_clim else None
    return result


if __name__ == "__main__":
    from rainfall import RainfallGenerator

    rng = random.Random(11)
    gen = RainfallGenerator(random.Random(3))
    series = [gen.next_day(d) for d in range(1, 366)]

    print("Forecast skill over one simulated year at Madurai's recorded rainfall\n")
    print(f"{'Forecast':<26} {'Rain days':>10} {'Accuracy':>9} {'Hit rate':>9} "
          f"{'False alarm':>12} {'Brier':>7} {'Skill':>7}")
    print("-" * 86)
    for name in ("zero-skill", "season+persistence", "perfect"):
        fc = make_forecast(name, random.Random(5))
        probs, outcomes, clim = [], [], []
        for i in range(len(series) - 1):
            tomorrow_doy = i + 2
            actual = series[i + 1][1]
            probs.append(fc.probability(series[i][1], tomorrow_doy, actual))
            outcomes.append(1 if actual else 0)
            clim.append(rain_day_probability(month_of_day(tomorrow_doy)))
        s = score_forecast(probs, outcomes, clim)
        print(f"{name:<26} {s['rain_day_rate_pct']:>9}% {s['forecast_accuracy_pct']:>8}% "
              f"{str(s['hit_rate_pct']):>9} {str(s['false_alarm_rate_pct']):>12} "
              f"{s['brier_score']:>7} {s['brier_skill_score']:>7}")
    print("\nSkill is the Brier skill score against the seasonal base rate: "
          "1.0 is a perfect forecast, 0.0 is no better than climatology.")
