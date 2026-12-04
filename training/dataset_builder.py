"""Point-in-time dataset assembly primitives for Radar.

This module deliberately accepts already-extracted records; source DBs are never
mutated. A feature is rejected if its availability timestamp is after observed_ts.
"""
from __future__ import annotations

from typing import Any, Iterable, Mapping


def build_point_in_time_rows(
    snapshots: Iterable[Mapping[str, Any]],
    labels_by_snapshot: Mapping[str, Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Join snapshots to labels by stable snapshot_id and enforce PIT boundaries.

    Snapshot schema:
      snapshot_id, observed_ts, features={name: value | {value, available_ts}}
    Label schema must include label_end_ts. Labels may be absent (unmatured rows
    are skipped rather than converted to negative examples).
    """
    output: list[dict[str, Any]] = []
    for snapshot in snapshots:
        snapshot_id = str(snapshot["snapshot_id"])
        label = labels_by_snapshot.get(snapshot_id)
        if not label:
            continue
        observed_ts = float(snapshot["observed_ts"])
        label_end_ts = float(label["label_end_ts"])
        if label_end_ts < observed_ts:
            raise ValueError(f"label_end_ts precedes observed_ts: {snapshot_id}")

        raw_features = snapshot.get("features") or {}
        features: dict[str, Any] = {}
        for name, item in raw_features.items():
            if isinstance(item, Mapping) and "value" in item:
                available_ts = float(item["available_ts"])
                if available_ts > observed_ts:
                    raise ValueError(f"future feature {name!r} in snapshot {snapshot_id}")
                features[str(name)] = item["value"]
            else:
                # Un-timestamped values are accepted only as part of a frozen
                # snapshot captured at observed_ts; source provenance is audited upstream.
                features[str(name)] = item

        output.append({
            "snapshot_id": snapshot_id,
            "observed_ts": observed_ts,
            "label_end_ts": label_end_ts,
            "symbol": str(snapshot.get("symbol", "")),
            "features": features,
            "labels": dict(label),
        })
    return output
