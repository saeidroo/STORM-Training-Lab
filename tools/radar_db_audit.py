#!/usr/bin/env python3
"""Read-only audit for the STORM Radar shared-learning SQLite database.

This tool never creates, updates, or deletes database records.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
from collections import Counter
from pathlib import Path
from typing import Any


EXPECTED = {
    "scout_sightings": ("id", "symbol", "ts", "price", "direction", "feature_snapshot_json"),
    "scout_outcomes": ("id", "sighting_id", "horizon", "due_ts", "resolved_ts", "return_pct", "result"),
    "scout_profit_focus_snapshots": (
        "id", "sighting_id", "observed_ts", "symbol", "direction", "rank",
        "score", "coverage", "status", "components_json", "blockers_json",
    ),
}


def _json(value: Any, default: Any) -> Any:
    if value in (None, ""):
        return default
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return default


def _table_names(con: sqlite3.Connection) -> set[str]:
    return {r[0] for r in con.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
    )}


def audit(path: Path, now_ts: float | None = None) -> dict[str, Any]:
    if not path.is_file():
        raise FileNotFoundError(path)
    uri = path.resolve().as_uri() + "?mode=ro"
    con = sqlite3.connect(uri, uri=True)
    con.row_factory = sqlite3.Row
    try:
        tables = _table_names(con)
        schemas = {}
        for table in sorted(tables):
            schemas[table] = [r["name"] for r in con.execute(f'PRAGMA table_info("{table}")')]
        report: dict[str, Any] = {
            "database": str(path.resolve()),
            "read_only": True,
            "tables": {},
            "schema": schemas,
            "missing_expected_columns": {},
        }
        for table, required in EXPECTED.items():
            if table not in tables:
                report["missing_expected_columns"][table] = list(required)
                continue
            missing = sorted(set(required) - set(schemas[table]))
            if missing:
                report["missing_expected_columns"][table] = missing
            report["tables"][table] = int(con.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0])

        if "scout_profit_focus_snapshots" in tables:
            cols = set(schemas["scout_profit_focus_snapshots"])
            def has(name: str) -> bool:
                return name in cols
            if has("status"):
                report["snapshot_status"] = [
                    dict(r) for r in con.execute(
                        "SELECT status, COUNT(*) AS n FROM scout_profit_focus_snapshots "
                        "GROUP BY status ORDER BY n DESC"
                    )
                ]
            if has("coverage"):
                report["snapshot_coverage"] = dict(con.execute(
                    "SELECT COUNT(*) AS n, MIN(coverage) AS min, "
                    "AVG(coverage) AS avg, MAX(coverage) AS max, "
                    "SUM(CASE WHEN coverage >= 0.60 THEN 1 ELSE 0 END) AS ge_060 "
                    "FROM scout_profit_focus_snapshots"
                ).fetchone())
            if has("components_json"):
                component_counts: Counter[str] = Counter()
                total = 0
                for row in con.execute("SELECT components_json FROM scout_profit_focus_snapshots"):
                    data = _json(row[0], {})
                    if isinstance(data, dict):
                        total += 1
                        for key, value in data.items():
                            if value is not None:
                                component_counts[key] += 1
                report["component_presence"] = {
                    key: {"present": n, "total": total, "coverage": round(n / total, 4) if total else None}
                    for key, n in sorted(component_counts.items())
                }
            if has("blockers_json"):
                blockers: Counter[str] = Counter()
                for row in con.execute("SELECT blockers_json FROM scout_profit_focus_snapshots"):
                    values = _json(row[0], [])
                    if isinstance(values, list):
                        blockers.update(str(x) for x in values)
                report["blockers"] = dict(blockers.most_common())
            if has("symbol"):
                report["distinct_snapshot_symbols"] = int(con.execute(
                    "SELECT COUNT(DISTINCT symbol) FROM scout_profit_focus_snapshots"
                ).fetchone()[0])

        if "scout_outcomes" in tables:
            cols = set(schemas["scout_outcomes"])
            required = {"horizon", "due_ts", "resolved_ts", "return_pct", "result"}
            if required.issubset(cols):
                now = now_ts
                if now is None:
                    import time
                    now = time.time()
                horizons = {}
                for row in con.execute(
                    "SELECT horizon, COUNT(*) AS total, "
                    "SUM(CASE WHEN due_ts IS NOT NULL AND due_ts <= ? THEN 1 ELSE 0 END) AS due, "
                    "SUM(CASE WHEN resolved_ts IS NOT NULL THEN 1 ELSE 0 END) AS resolved, "
                    "SUM(CASE WHEN return_pct IS NOT NULL THEN 1 ELSE 0 END) AS has_return, "
                    "SUM(CASE WHEN result IS NOT NULL THEN 1 ELSE 0 END) AS has_result "
                    "FROM scout_outcomes GROUP BY horizon ORDER BY horizon", (now,)
                ):
                    horizons[str(row["horizon"])] = dict(row)
                report["outcomes_by_horizon"] = horizons
        return report
    finally:
        con.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path, help="Path to data/storm_learning.sqlite3")
    parser.add_argument("--now-ts", type=float, default=None, help="Override current Unix timestamp for reproducible audit")
    parser.add_argument("--output", type=Path, default=None, help="Optional JSON report path")
    args = parser.parse_args()
    result = audit(args.database, args.now_ts)
    rendered = json.dumps(result, ensure_ascii=False, indent=2, default=str)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
