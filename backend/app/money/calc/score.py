"""Our own estimate of how a lender would see this person. It is NOT the credit bureau's score.

Points out of 100, whole numbers, every part rounded down:
- debt load (35): payments up to 20% of income 35; up to 35% 25; up to 50% 12; above 0.
- payments on time (30): 30 x the share of expected payments that were made.
- income history (15): 15 x months of regular income / 6, at most 15.
- confirmed income (10): 10 x the confirmed share of income.
- cushion (10): 10 x months of spending held / 3, at most 10.
Bands: 70 and above strong, 45-69 fair, below weak.
"""

from __future__ import annotations

import math


def _clamp(value: float) -> float:
    return max(0.0, min(1.0, value))


def estimate(
    dsti: float | None,
    on_time_share: float,
    income_months: int,
    income_confirmed_share: float,
    cushion_months: float,
) -> dict:
    load = 0.0 if dsti is None else dsti
    debt_points = 35 if load <= 0.20 else 25 if load <= 0.35 else 12 if load <= 0.50 else 0
    parts = [
        ("debt_load", debt_points, 35, round(load, 4)),
        ("on_time", math.floor(30 * _clamp(on_time_share)), 30, round(on_time_share, 3)),
        ("income_history", math.floor(15 * _clamp(income_months / 6)), 15, income_months),
        (
            "income_confirmed",
            math.floor(10 * _clamp(income_confirmed_share)),
            10,
            round(income_confirmed_share, 3),
        ),
        ("cushion", math.floor(10 * _clamp(cushion_months / 3)), 10, round(cushion_months, 2)),
    ]
    points = sum(p[1] for p in parts)
    return {
        "points": points,
        "band": "strong" if points >= 70 else "fair" if points >= 45 else "weak",
        "factors": [
            {
                "key": key,
                "effect": "+" if got * 2 >= top else "-",
                "value": value,
                "points": got,
                "max": top,
            }
            for key, got, top, value in parts
        ],
    }
