"""Independent Radar outcome labels. Percent values are expressed in percentage points."""
from __future__ import annotations

from typing import Literal

HORIZON_MAJOR_MOVE_PCT: dict[str, float] = {
    "1h": 10.0,
    "4h": 15.0,
    "24h": 25.0,
    "3d": 40.0,
    "7d": 60.0,
}


def profitability_label(net_directional_return_pct: float | None, *, ambiguous: bool = False) -> int | None:
    """Return +1/-1/0 for net profitable/losing/flat; None for ambiguous or missing."""
    if ambiguous or net_directional_return_pct is None:
        return None
    if net_directional_return_pct > 0:
        return 1
    if net_directional_return_pct < 0:
        return -1
    return 0


def major_move_label(
    net_directional_return_pct: float | None,
    horizon: str,
    *,
    ambiguous: bool = False,
    adverse_reference_pct: float = 2.0,
) -> int | None:
    """Label large favorable (+1), adverse (-1), or neither (0) net movement."""
    if ambiguous or net_directional_return_pct is None:
        return None
    if horizon not in HORIZON_MAJOR_MOVE_PCT:
        raise ValueError(f"unsupported horizon: {horizon}")
    threshold = HORIZON_MAJOR_MOVE_PCT[horizon]
    if net_directional_return_pct >= threshold:
        return 1
    if net_directional_return_pct <= -abs(adverse_reference_pct):
        return -1
    return 0


def intrabar_barrier_result(
    *,
    target_touched: bool,
    adverse_touched: bool,
    ordering_known: bool,
    target_first: bool | None = None,
) -> Literal["target", "adverse", "ambiguous", "none"]:
    """Resolve same-bar target/adverse touches without assuming an unknown order."""
    if target_touched and adverse_touched:
        if not ordering_known or target_first is None:
            return "ambiguous"
        return "target" if target_first else "adverse"
    if target_touched:
        return "target"
    if adverse_touched:
        return "adverse"
    return "none"
