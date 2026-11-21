"""One number for how the money is doing, with the parts it is made of.

Points out of 100, every part a whole number rounded down:
- savings rate (30): full at 20% of income saved, in proportion below.
- cushion (25): full at 3 months of spending held, in proportion below.
- debt load (25): full up to 20% of income, nothing at 50%, a straight line between.
- subscriptions (10): full up to 2% of spending, nothing at 10%, a straight line between.
- idle money (10): full when nothing sits idle, nothing when half the balance does.
"""

from __future__ import annotations

import math


def _clamp(value: float) -> float:
    return max(0.0, min(1.0, value))


def _falling(value: float, full_until: float, zero_at: float) -> float:
    """1 up to `full_until`, 0 from `zero_at`, a straight line between."""
    return _clamp((zero_at - value) / (zero_at - full_until))


def score(
    savings_rate: float,
    cushion_months: float,
    dsti: float | None,
    subscriptions_share: float,
    idle_share: float,
) -> dict:
    load = 0.0 if dsti is None else dsti
    parts = [
        ("savings_rate", 30, _clamp(savings_rate / 0.20), round(savings_rate, 3)),
        ("cushion", 25, _clamp(cushion_months / 3), round(cushion_months, 2)),
        ("debt_load", 25, _falling(load, 0.20, 0.50), round(load, 4)),
        (
            "subscriptions",
            10,
            _falling(subscriptions_share, 0.02, 0.10),
            round(subscriptions_share, 4),
        ),
        ("idle", 10, _falling(idle_share, 0.0, 0.50), round(idle_share, 3)),
    ]
    rows = [
        # 1e-9: a share that is exactly a whole number of points must not lose one to a float.
        {"key": key, "points": math.floor(top * part + 1e-9), "max": top, "value": value}
        for key, top, part, value in parts
    ]
    return {"points": sum(r["points"] for r in rows), "parts": rows}
