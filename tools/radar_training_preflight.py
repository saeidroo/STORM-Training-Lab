#!/usr/bin/env python3
"""Read-only Stage 1 preflight for STORM Radar historical training.

This stage only audits the Bybit OHLCV archive and smoke-tests the exact
Radar Profit Focus scorer in the supplied TradingSignalAIPro source tree.
It does NOT generate training labels, fit a model, or modify either database.
"""
from __future__ import annotations

import argparse
import csv
import importlib.util
import json
import math
import re
import sqlite3
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REQUIRED_TIMEFRAMES = {"1h": 3_600_000, "4h": 14_400_000, "1d": 86_400_000}
EXPECTED_RADAR_COMPONENTS = (
    "structure_timing", "directional_flow", "market_alignment",
    "liquidity_data_quality", "live_microstructure", "historical_net_edge",
)
EXPECTED_EXPERIENCE_TABLES = {
    "scout_sightings", "scout_outcomes", "scout_profit_focus_snapshots",
}


def _json_write(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")
    tmp.replace(path)


def _table_names(con: sqlite3.Connection) -> set[str]:
    return {str(r[0]) for r in con.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}


def _columns(con: sqlite3.Connection, table: str) -> set[str]:
    return {str(r[1]) for r in con.execute(f'PRAGMA table_info("{table}")')}


def _ro_connect(path: Path) -> sqlite3.Connection:
    if not path.is_file():
        raise FileNotFoundError(path)
    uri = path.resolve().as_uri() + "?mode=ro"
    con = sqlite3.connect(uri, uri=True, timeout=30)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA query_only=ON")
    return con


def _finite(value: Any) -> float | None:
    try:
        x = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return x if math.isfinite(x) else None


def _utc(ms: int | None) -> str | None:
    if ms is None:
        return None
    try:
        return datetime.fromtimestamp(ms / 1000.0, tz=timezone.utc).isoformat()
    except (OverflowError, OSError, ValueError):
        return None


def _empty_coin(coin_id: str, symbol: str) -> dict[str, Any]:
    return {
        "coin_id": coin_id,
        "symbol": symbol,
        "market_symbols": set(),
        "timeframes": {tf: {"rows": 0, "closed_valid_rows": 0, "invalid_rows": 0,
                             "not_closed_rows": 0, "unaligned_rows": 0, "duplicate_timestamp_rows": 0,
                             "first_ts_ms": None, "last_ts_ms": None,
                             "missing_intervals": 0, "max_gap_ms": 0}
                       for tf in REQUIRED_TIMEFRAMES},
    }


def audit_bybit_archive(db_path: Path, now_ms: int | None = None) -> dict[str, Any]:
    now_ms = int(time.time() * 1000) if now_ms is None else int(now_ms)
    con = _ro_connect(db_path)
    try:
        tables = _table_names(con)
        if "market_ohlcv" not in tables:
            return {"status": "BLOCKED", "reason": "missing_market_ohlcv_table",
                    "database": str(db_path), "tables": sorted(tables), "coins": []}

        market_cols = _columns(con, "market_ohlcv")
        required_cols = {"exchange", "coin_id", "symbol", "market_symbol", "timeframe",
                         "timestamp_ms", "open", "high", "low", "close", "volume"}
        missing_cols = sorted(required_cols - market_cols)
        if missing_cols:
            return {"status": "BLOCKED", "reason": "missing_required_columns",
                    "missing_columns": missing_cols, "database": str(db_path), "coins": []}

        timeframe_rows = [dict(r) for r in con.execute(
            "SELECT timeframe, COUNT(*) AS rows FROM market_ohlcv "
            "WHERE lower(exchange)='bybit' GROUP BY timeframe ORDER BY timeframe")]
        all_rows = int(con.execute("SELECT COUNT(*) FROM market_ohlcv").fetchone()[0])
        bybit_rows = int(con.execute(
            "SELECT COUNT(*) FROM market_ohlcv WHERE lower(exchange)='bybit'").fetchone()[0])
        coins: dict[tuple[str, str], dict[str, Any]] = {}
        sql = """SELECT coin_id,symbol,market_symbol,timeframe,timestamp_ms,
                        open,high,low,close,volume
                 FROM market_ohlcv
                 WHERE lower(exchange)='bybit' AND timeframe IN ('1h','4h','1d')
                 ORDER BY coin_id,timeframe,timestamp_ms"""
        cur = con.execute(sql)
        while True:
            batch = cur.fetchmany(50_000)
            if not batch:
                break
            for row in batch:
                coin_id = str(row["coin_id"] or "").strip()
                symbol = str(row["symbol"] or "").strip().upper()
                if not coin_id or not symbol:
                    continue
                key = (coin_id, symbol)
                coin = coins.setdefault(key, _empty_coin(coin_id, symbol))
                tf = str(row["timeframe"])
                if tf not in REQUIRED_TIMEFRAMES:
                    continue
                stat = coin["timeframes"][tf]
                stat["rows"] += 1
                market_symbol = str(row["market_symbol"] or "").strip()
                if market_symbol:
                    coin["market_symbols"].add(market_symbol)

                try:
                    ts = int(row["timestamp_ms"])
                except (TypeError, ValueError, OverflowError):
                    stat["invalid_rows"] += 1
                    continue
                interval = REQUIRED_TIMEFRAMES[tf]
                if ts < 0 or ts % interval != 0:
                    stat["unaligned_rows"] += 1
                    continue
                o, h, l, c, v = (_finite(row[k]) for k in ("open", "high", "low", "close", "volume"))
                valid = (None not in (o, h, l, c, v) and o > 0 and h > 0 and l > 0 and c > 0
                         and v >= 0 and h >= l and l <= o <= h and l <= c <= h)
                if not valid:
                    stat["invalid_rows"] += 1
                    continue
                if ts + interval > now_ms:
                    stat["not_closed_rows"] += 1
                    continue
                stat["closed_valid_rows"] += 1
                if stat["first_ts_ms"] is None:
                    stat["first_ts_ms"] = ts
                if stat["last_ts_ms"] is not None:
                    gap = ts - int(stat["last_ts_ms"])
                    if gap == 0:
                        stat["duplicate_timestamp_rows"] += 1
                    elif gap > interval:
                        stat["missing_intervals"] += max(0, gap // interval - 1)
                    if gap > stat["max_gap_ms"]:
                        stat["max_gap_ms"] = gap
                if stat["last_ts_ms"] is None or ts > int(stat["last_ts_ms"]):
                    stat["last_ts_ms"] = ts

        schema_contract = {
            "market_type_column_present": "market_type" in market_cols,
            "quote_column_present": "quote" in market_cols,
            "source_timestamp_column_present": bool({"source_ts_ms", "source_timestamp_ms"} & market_cols),
            "received_timestamp_column_present": bool({"received_ts_ms", "received_timestamp_ms", "fetched_at_ms"} & market_cols),
        }
        prelisting = {"rows": 0, "synthetic_rows": None}
        if "prelisting_flatline" in tables:
            pc = _columns(con, "prelisting_flatline")
            prelisting["rows"] = int(con.execute("SELECT COUNT(*) FROM prelisting_flatline").fetchone()[0])
            if "synthetic" in pc:
                prelisting["synthetic_rows"] = int(con.execute(
                    "SELECT COUNT(*) FROM prelisting_flatline WHERE synthetic=1").fetchone()[0])

        output_coins = []
        for coin in coins.values():
            tf_stats = coin["timeframes"]
            required_present = all(tf_stats[tf]["closed_valid_rows"] > 0 for tf in REQUIRED_TIMEFRAMES)
            no_invalid = all(
                tf_stats[tf]["invalid_rows"] == 0
                and tf_stats[tf]["unaligned_rows"] == 0
                and tf_stats[tf]["duplicate_timestamp_rows"] == 0
                for tf in REQUIRED_TIMEFRAMES
            )
            ready = required_present and no_invalid and bool(coin["market_symbols"])
            output_coins.append({
                "coin_id": coin["coin_id"], "symbol": coin["symbol"],
                "market_symbols": sorted(coin["market_symbols"]),
                "candle_archive_ready": ready,
                "full_radar_training_eligible": False,
                "reason": ("minimum_archive_checks_passed_but_gaps_and_feature_inputs_still_need_stage2_review"
                           if ready else "missing_timeframe_or_invalid_or_unaligned_or_duplicate_candle_or_market_symbol"),
                "timeframes": {
                    tf: {
                        **stats,
                        "first_utc": _utc(stats["first_ts_ms"]),
                        "last_utc": _utc(stats["last_ts_ms"]),
                    } for tf, stats in tf_stats.items()
                },
                "market_symbols_count": len(coin["market_symbols"]),
            })
        output_coins.sort(key=lambda x: x["symbol"])
        eligible = [x for x in output_coins if x["candle_archive_ready"]]
        non_bybit_rows = all_rows - bybit_rows
        timeframe_map = {r["timeframe"]: r["rows"] for r in timeframe_rows}
        available = sorted(timeframe_map)
        return {
            "status": "CANDLE_ARCHIVE_READY" if eligible else "BLOCKED",
            "database": str(db_path.resolve()),
            "database_bytes": db_path.stat().st_size,
            "read_only": True,
            "table_names": sorted(tables),
            "total_market_rows": all_rows,
            "bybit_rows": bybit_rows,
            "non_bybit_rows_excluded": non_bybit_rows,
            "bybit_rows_by_timeframe": timeframe_rows,
            "required_timeframes_for_stage1": sorted(REQUIRED_TIMEFRAMES),
            "available_timeframes": available,
            "has_15m": "15m" in timeframe_map,
            "prelisting_flatline_audit_only_not_training_data": prelisting,
            "market_data_contract": schema_contract,
            "market_contract_complete": schema_contract["market_type_column_present"] and schema_contract["quote_column_present"],
            "coin_count_bybit": len(output_coins),
            "candle_archive_ready_coin_count": len(eligible),
            "coins": output_coins,
            "important_limit": (
                "This SQLite archive contains candle data only. It cannot prove historical live orderbook, "
                "cross-venue microstructure, independent quote corroboration, or verified exchange taker-flow. "
                "Therefore candle_archive_ready is NOT full Radar eligibility."
            ),
        }
    finally:
        con.close()


def audit_radar_experience(db_path: Path | None) -> dict[str, Any]:
    if db_path is None:
        return {"status": "NOT_PROVIDED", "read_only": True}
    if not db_path.is_file():
        return {"status": "MISSING", "database": str(db_path), "read_only": True}
    con = _ro_connect(db_path)
    try:
        tables = _table_names(con)
        missing = sorted(EXPECTED_EXPERIENCE_TABLES - tables)
        report: dict[str, Any] = {
            "database": str(db_path.resolve()), "read_only": True,
            "tables": {name: int(con.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone()[0])
                       for name in sorted(EXPECTED_EXPERIENCE_TABLES & tables)},
            "missing_tables": missing,
        }
        if missing:
            report["status"] = "INCOMPLETE_SCHEMA"
            return report
        scols = _columns(con, "scout_profit_focus_snapshots")
        required = {"status", "coverage", "direction", "rank", "sighting_id", "observed_ts", "symbol"}
        if required - scols:
            report["status"] = "INCOMPLETE_SCHEMA"
            report["missing_snapshot_columns"] = sorted(required - scols)
            return report
        report["eligible_snapshot_contract"] = {
            "status_in": ["TOP_CANDIDATE", "STRONG_WATCH"],
            "coverage_minimum": 0.55,
            "direction_in": ["up", "down"],
            "rank_minimum": 1,
        }
        report["eligible_snapshot_count"] = int(con.execute(
            """SELECT COUNT(*) FROM scout_profit_focus_snapshots
               WHERE status IN ('TOP_CANDIDATE','STRONG_WATCH') AND coverage>=0.55
                 AND direction IN ('up','down') AND rank>=1""").fetchone()[0])
        report["eligible_symbols"] = int(con.execute(
            """SELECT COUNT(DISTINCT symbol) FROM scout_profit_focus_snapshots
               WHERE status IN ('TOP_CANDIDATE','STRONG_WATCH') AND coverage>=0.55
                 AND direction IN ('up','down') AND rank>=1""").fetchone()[0])
        outcomes = {}
        for horizon in ("4h", "24h"):
            row = con.execute(
                """SELECT COUNT(*) AS joined,
                          SUM(CASE WHEN o.resolved_ts IS NOT NULL AND o.resolved_ts>=o.due_ts
                                   AND o.return_pct IS NOT NULL AND o.result IN ('success','fake','neutral')
                                   THEN 1 ELSE 0 END) AS matured_valid
                   FROM scout_profit_focus_snapshots p
                   JOIN scout_outcomes o ON o.sighting_id=p.sighting_id AND o.horizon=?
                   WHERE p.status IN ('TOP_CANDIDATE','STRONG_WATCH') AND p.coverage>=0.55
                     AND p.direction IN ('up','down') AND p.rank>=1""", (horizon,)).fetchone()
            outcomes[horizon] = dict(row)
        report["matured_eligible_outcomes"] = outcomes
        report["status"] = "AUDITED"
        return report
    finally:
        con.close()


def smoke_test_real_radar(main_app_root: Path | None) -> dict[str, Any]:
    if main_app_root is None:
        return {"status": "NOT_PROVIDED"}
    radar_file = main_app_root / "backend" / "storm_profit_ranking.py"
    trainer_file = main_app_root / "backend" / "storm_continuous_learning.py"
    validation_file = main_app_root / "backend" / "storm_profit_validation.py"
    missing = [str(p) for p in (radar_file, trainer_file, validation_file) if not p.is_file()]
    result: dict[str, Any] = {
        "main_app_root": str(main_app_root.resolve()),
        "radar_scorer_file": str(radar_file),
        "trainer_file_present": trainer_file.is_file(),
        "validation_file_present": validation_file.is_file(),
        "expected_components": list(EXPECTED_RADAR_COMPONENTS),
        "missing_files": missing,
    }
    if missing:
        result["status"] = "BLOCKED_SOURCE_FILES_MISSING"
        return result
    try:
        spec = importlib.util.spec_from_file_location("storm_profit_ranking_preflight", radar_file)
        if spec is None or spec.loader is None:
            raise ImportError("cannot build module spec")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        item = {
            "symbol": "PREFLIGHTUSDT", "direction": "up", "phase": "early",
            "fresh": True, "verified": True, "technical_brain_candle_verified": True,
            "price_quote_quality": "single_source", "volume_usd": 2_000_000,
            "mtf": {"checked": True, "status": "aligned", "direction": "up", "aligned": True},
            "features": {"candle_score": 72.0, "fresh_breakout": True,
                         "buy_pressure_ratio": 0.65, "buy_flow_persistence": 0.62,
                         "buy_pressure_change": 0.04, "pre_pump_score": 70.0,
                         "pre_pump_grade": "candle_proxy", "volume_acceleration_ratio": 1.4},
        }
        scored = module.score_profit_focus_candidate(item)
        components = scored.get("components") or {}
        if set(components) != set(EXPECTED_RADAR_COMPONENTS):
            raise AssertionError(f"Radar component set mismatch: {sorted(components)}")
        if scored.get("read_only") is not True or scored.get("real_orders_enabled") is not False:
            raise AssertionError("Radar scorer safety flags do not match the read-only contract")
        if not (0 <= float(scored.get("score", -1)) <= 100):
            raise AssertionError("Radar score outside [0,100]")
        result.update({
            "status": "PASS",
            "method_version": getattr(module, "METHOD_VERSION", None),
            "weights": getattr(module, "WEIGHTS", {}),
            "smoke_test_score": scored.get("score"),
            "smoke_test_coverage": scored.get("coverage"),
            "smoke_test_status": scored.get("status"),
            "components_returned": components,
            "smoke_test_only": True,
            "note": "This proves the actual scorer imports and executes. It is not a historical backtest or model validation.",
        })
    except Exception as exc:  # surfaced in report; do not hide integration errors
        result.update({"status": "FAILED", "error": f"{type(exc).__name__}: {exc}"})

    try:
        source = trainer_file.read_text(encoding="utf-8", errors="replace")
        constants = {}
        for key in ("MIN_TOTAL_SAMPLES", "MIN_TRAIN_SAMPLES", "MIN_HOLDOUT_SAMPLES",
                    "MIN_TRAIN_PER_CLASS", "MIN_HOLDOUT_PER_CLASS", "MIN_UNIQUE_SYMBOLS_PER_SPLIT",
                    "RADAR_PRIORITY_MIN_HOLDOUT_SAMPLES", "RADAR_PRIORITY_MIN_TOP_SAMPLES"):
            m = re.search(rf"^\s*{key}\s*=\s*([^\n#]+)", source, re.MULTILINE)
            if m:
                constants[key] = m.group(1).strip()
        m = re.search(r"^\s*HORIZONS\s*=\s*([^\n]+)", source, re.MULTILINE)
        if m:
            constants["HORIZONS"] = m.group(1).strip()
        result["existing_main_app_trainer_contract"] = constants
    except OSError as exc:
        result["trainer_contract_read_error"] = str(exc)
    return result


def write_coin_csv(path: Path, coins: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = ["coin_id", "symbol", "candle_archive_ready", "full_radar_training_eligible",
              "reason", "market_symbols_count"]
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for row in coins:
            writer.writerow({k: row.get(k) for k in fields})


def run(args: argparse.Namespace) -> tuple[dict[str, Any], int]:
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)
    archive = audit_bybit_archive(args.ohlcv_db)
    experience = audit_radar_experience(args.radar_db) if args.radar_db else {"status": "NOT_PROVIDED"}
    radar = smoke_test_real_radar(args.main_app_root) if args.main_app_root else {"status": "NOT_PROVIDED"}

    full_radar_ready = False
    blockers = []
    if archive.get("status") != "CANDLE_ARCHIVE_READY":
        blockers.append("bybit_candle_archive_not_ready")
    if not archive.get("market_contract_complete"):
        blockers.append("market_type_or_quote_provenance_missing")
    if radar.get("status") != "PASS":
        blockers.append("real_radar_scorer_integration_not_verified")
    blockers.extend([
        "historical_orderbook_and_cross_venue_microstructure_not_in_candle_archive",
        "verified_exchange_taker_flow_history_not_proven",
        "historical_radar_feature_snapshots_and_outcomes_must_be_reconstructed_point_in_time",
    ])

    report = {
        "project": "STORM Training Lab",
        "scope": "Radar only; no Genesis; no main-app writes; no live orders",
        "stage": 1,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "input": {"bybit_ohlcv_db": str(args.ohlcv_db.resolve()),
                  "radar_experience_db": str(args.radar_db.resolve()) if args.radar_db else None,
                  "main_app_root": str(args.main_app_root.resolve()) if args.main_app_root else None},
        "bybit_archive": archive,
        "radar_experience": experience,
        "real_radar_integration": radar,
        "full_radar_historical_training_ready": full_radar_ready,
        "blockers": blockers,
        "next_stage": "build point-in-time historical feature adapter and resumable replay engine; do not start model fitting yet",
    }
    _json_write(output / "preflight_report.json", report)
    _json_write(output / "candle_archive_candidates.json", {
        "classification": "archive_precheck_only_not_full_radar_eligible",
        "coins": [x for x in archive.get("coins", []) if x.get("candle_archive_ready")],
    })
    write_coin_csv(output / "candle_archive_candidates.csv", archive.get("coins", []))

    if archive.get("status") != "CANDLE_ARCHIVE_READY":
        return report, 2
    if args.main_app_root is not None and radar.get("status") != "PASS":
        return report, 3
    return report, 0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ohlcv-db", type=Path, required=True, help="Bybit-only OHLCV SQLite archive")
    parser.add_argument("--radar-db", type=Path, default=None, help="Optional storm_learning.sqlite3 copy")
    parser.add_argument("--main-app-root", type=Path, default=None,
                        help="TradingSignalAIPro root; used only to smoke-test the real Radar scorer")
    parser.add_argument("--output-dir", type=Path, default=Path("reports/preflight"))
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        report, code = run(args)
    except (OSError, sqlite3.Error, ValueError) as exc:
        print(f"PREFLIGHT_ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 10
    print(json.dumps({
        "stage": report["stage"],
        "archive_status": report["bybit_archive"].get("status"),
        "bybit_coins": report["bybit_archive"].get("coin_count_bybit"),
        "candle_archive_ready_coins": report["bybit_archive"].get("candle_archive_ready_coin_count"),
        "radar_scorer_test": report["real_radar_integration"].get("status"),
        "full_radar_training_ready": report["full_radar_historical_training_ready"],
        "blockers": report["blockers"],
    }, ensure_ascii=False, indent=2))
    print(f"REPORT_DIR={args.output_dir.resolve()}")
    return code


if __name__ == "__main__":
    raise SystemExit(main())