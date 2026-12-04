"""Read-only Stage3 Radar dataset builder.

Reads scout_profit_focus_snapshots ⋈ scout_sightings ⋈ scout_outcomes.
The source SQLite database is opened using SQLite URI mode=ro.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from .labeler import HORIZON_MAJOR_MOVE_PCT, label_outcome

ELIGIBLE_STATUSES = {"TOP_CANDIDATE", "STRONG_WATCH"}
MIN_COVERAGE = 0.55
COOLDOWN_SECONDS = 6 * 60 * 60
FORBIDDEN_FEATURE_KEYS = {
    "return", "return_pct", "net_return_pct", "net_directional_return_pct",
    "mfe", "mfe_pct", "mae", "mae_pct", "label", "labels", "outcome",
    "result", "resolved_ts", "due_ts", "y_profitability", "y_major_move",
}


def _json_object(value: Any) -> dict:
    if isinstance(value, dict):
        return value
    try:
        parsed = json.loads(value or "{}")
    except (TypeError, ValueError):
        return {}
    return parsed if isinstance(parsed, dict) else {}


def _safe_features(snapshot: dict, sighting: dict) -> dict:
    components = _json_object(snapshot.get("components_json"))
    captured = _json_object(sighting.get("feature_snapshot_json"))
    merged = {
        "rank": snapshot.get("rank"),
        "base_rank": snapshot.get("base_rank"),
        "score": snapshot.get("score"),
        "coverage": snapshot.get("coverage"),
        "candidate_count": snapshot.get("candidate_count"),
        "components": components,
        "phase": sighting.get("phase"),
        "verified": sighting.get("verified"),
        "pattern": sighting.get("pattern"),
        "market_regime": sighting.get("market_regime"),
        "snapshot_features": captured,
    }
    def forbidden_key(key: Any) -> bool:
        name = str(key).lower()
        return (name in FORBIDDEN_FEATURE_KEYS
                or any(token in name for token in ("return", "mfe", "mae", "outcome", "label", "resolved", "due_ts")))

    def clean(value):
        if isinstance(value, dict):
            return {str(k): clean(v) for k, v in value.items()
                    if not forbidden_key(k)}
        if isinstance(value, list):
            return [clean(v) for v in value]
        return value
    return clean(merged)


def build_dataset(db_path: str | Path, horizon: str = "24h") -> dict:
    if horizon not in HORIZON_MAJOR_MOVE_PCT:
        raise ValueError(f"unsupported horizon: {horizon}")
    path = Path(db_path).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(path)
    uri = f"{path.as_uri()}?mode=ro"
    con = sqlite3.connect(uri, uri=True)
    con.row_factory = sqlite3.Row
    try:
        required = {"scout_profit_focus_snapshots", "scout_sightings", "scout_outcomes"}
        tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        missing = required - tables
        if missing:
            return {"status": "not_ready", "reason": "missing_tables", "missing_tables": sorted(missing),
                    "horizon": horizon, "rows": [], "counts": {"joined": 0}}
        query = """
        SELECT p.id AS snapshot_id, p.sighting_id, p.observed_ts, p.symbol,
               p.direction AS snapshot_direction, p.rank, p.base_rank, p.score,
               p.coverage, p.status, p.candidate_count, p.components_json,
               s.ts AS sighting_ts, s.direction AS ledger_direction, s.phase,
               s.verified, s.pattern, s.market_regime, s.feature_snapshot_json,
               o.id AS outcome_id, o.horizon, o.due_ts, o.resolved_ts, o.return_pct,
               o.result, o.net_directional_return_pct, o.round_trip_cost_pct,
               o.cost_model_version
        FROM scout_profit_focus_snapshots p
        JOIN scout_sightings s ON s.id = p.sighting_id
        JOIN scout_outcomes o ON o.sighting_id = s.id
        WHERE o.horizon = ?
        ORDER BY p.observed_ts ASC, p.id ASC
        """
        rows = [dict(r) for r in con.execute(query, (horizon,)).fetchall()]
    finally:
        con.close()

    counts = {"joined": len(rows), "eligible": 0, "rejected_status": 0,
              "rejected_coverage": 0, "rejected_direction": 0, "rejected_cooldown": 0,
              "untrainable_outcome": 0, "included": 0}
    candidates = []
    for row in rows:
        if str(row.get("status") or "").upper() not in ELIGIBLE_STATUSES:
            counts["rejected_status"] += 1
            continue
        try:
            coverage = float(row.get("coverage"))
        except (TypeError, ValueError):
            coverage = -1
        if coverage < MIN_COVERAGE:
            counts["rejected_coverage"] += 1
            continue
        direction = str(row.get("snapshot_direction") or "").lower()
        ledger_direction = str(row.get("ledger_direction") or "").lower()
        if direction not in {"up", "down"} or direction != ledger_direction:
            counts["rejected_direction"] += 1
            continue
        counts["eligible"] += 1
        label = label_outcome(
            horizon=horizon, direction=direction,
            raw_return_pct=row.get("return_pct"),
            net_directional_return_pct=row.get("net_directional_return_pct"),
            round_trip_cost_pct=row.get("round_trip_cost_pct"),
            result=row.get("result"), due_ts=row.get("due_ts"), resolved_ts=row.get("resolved_ts"),
        )
        if not label["trainable"]:
            counts["untrainable_outcome"] += 1
            continue
        row["_label"] = label
        candidates.append(row)

    # Deterministic cooldown, chronological; first eligible matured observation wins.
    last_seen: dict[tuple[str, str], float] = {}
    output = []
    for row in candidates:
        key = (str(row["symbol"]).upper(), str(row["snapshot_direction"]).lower())
        ts = float(row["observed_ts"])
        if key in last_seen and ts - last_seen[key] < COOLDOWN_SECONDS:
            counts["rejected_cooldown"] += 1
            continue
        last_seen[key] = ts
        label = row["_label"]
        output.append({
            "snapshot_id": row["snapshot_id"], "sighting_id": row["sighting_id"],
            "outcome_id": row["outcome_id"], "symbol": row["symbol"],
            "direction": row["snapshot_direction"], "horizon": horizon,
            "observed_ts": float(row["observed_ts"]),
            "label_end_ts": float(row["resolved_ts"]),
            "features": _safe_features(row, row),
            "y_profitability": label["y_profitability"],
            "y_major_move": label["y_major_move"],
            "adverse_failure": label["adverse_failure"],
            "stage3_result": label["stage3_result"],
            "net_return_pct": label["net_return_pct"],
            "round_trip_cost_pct": row.get("round_trip_cost_pct"),
            "cost_model_version": row.get("cost_model_version"),
        })
    counts["included"] = len(output)
    return {"status": "ready" if output else "not_ready", "horizon": horizon,
            "threshold_pct": HORIZON_MAJOR_MOVE_PCT[horizon], "counts": counts, "rows": output}
