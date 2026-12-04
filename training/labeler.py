"""Stage3-aligned labels for Radar Profit Focus snapshots.

Only matured, directionally interpretable outcomes with valid costs are trainable.
Percent values use percentage points (e.g. 2.5 means 2.5%).
"""
from __future__ import annotations

import math
from typing import Any

HORIZON_MAJOR_MOVE_PCT = {"1h": 10.0, "4h": 15.0, "24h": 25.0, "3d": 40.0, "7d": 60.0}
UNTRAINABLE_RESULTS = {"late_observation", "pending", "missing", "ambiguous", "invalid"}
ADVERSE_FAILURE_PCT = 2.0


def _finite(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if math.isfinite(number) else None


def directional_net_return(raw_return_pct: Any, direction: str, cost_pct: Any) -> float | None:
    """Convert raw price return to the candidate direction, then subtract round-trip cost."""
    raw, cost = _finite(raw_return_pct), _finite(cost_pct)
    side = str(direction or "").strip().lower()
    if raw is None or cost is None or cost < 0 or side not in {"up", "down"}:
        return None
    return (raw if side == "up" else -raw) - cost


def label_outcome(
    *,
    horizon: str,
    direction: str,
    raw_return_pct: Any = None,
    net_directional_return_pct: Any = None,
    round_trip_cost_pct: Any = None,
    result: str | None = None,
    due_ts: Any = None,
    resolved_ts: Any = None,
) -> dict[str, Any]:
    """Return independent profitability and major-move labels plus audit fields.

    A stored net_directional_return_pct is authoritative when present because
    Stage3 has already applied its versioned cost model. Otherwise calculate
    signed(raw_return_pct)-round_trip_cost_pct.
    """
    if horizon not in HORIZON_MAJOR_MOVE_PCT:
        raise ValueError(f"unsupported horizon: {horizon}")
    side = str(direction or "").strip().lower()
    due, resolved = _finite(due_ts), _finite(resolved_ts)
    raw, cost = _finite(raw_return_pct), _finite(round_trip_cost_pct)
    net = _finite(net_directional_return_pct)
    reason = None

    if side not in {"up", "down"}:
        reason = "unknown_direction"
    elif str(result or "").lower() in UNTRAINABLE_RESULTS:
        reason = f"untrainable_result:{str(result).lower()}"
    elif due is not None and resolved is not None and resolved < due:
        reason = "resolved_before_due"
    elif resolved is None:
        reason = "unresolved_outcome"
    elif cost is None or cost < 0:
        reason = "invalid_or_missing_cost"
    elif net is None:
        net = directional_net_return(raw, side, cost)
        if net is None:
            reason = "invalid_or_missing_return"

    if reason:
        return {"trainable": False, "reason": reason, "net_return_pct": net,
                "y_profitability": None, "y_major_move": None,
                "adverse_failure": None, "stage3_result": None}

    adverse = net <= -ADVERSE_FAILURE_PCT
    major = 1 if net >= HORIZON_MAJOR_MOVE_PCT[horizon] else 0
    return {
        "trainable": True, "reason": None, "net_return_pct": net,
        "y_profitability": int(net > 0),
        "y_major_move": major,
        "adverse_failure": int(adverse),
        "stage3_result": "fake" if adverse else ("major_move" if major else "non_major"),
    }
