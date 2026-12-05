import argparse
import sqlite3
from pathlib import Path

from tools.radar_training_preflight import audit_bybit_archive, smoke_test_real_radar, run


def make_archive(path: Path):
    with sqlite3.connect(path) as con:
        con.executescript("""
        CREATE TABLE market_ohlcv (
            exchange TEXT, coin_id TEXT, symbol TEXT, market_symbol TEXT,
            timeframe TEXT, timestamp_ms INTEGER, open REAL, high REAL,
            low REAL, close REAL, volume REAL, fetched_at_ms INTEGER,
            PRIMARY KEY(exchange, coin_id, timeframe, timestamp_ms)
        );
        CREATE TABLE prelisting_flatline (
            exchange TEXT, coin_id TEXT, symbol TEXT, timeframe TEXT,
            flat_start_ms INTEGER, flat_end_ms INTEGER, entry_price REAL,
            synthetic INTEGER, reason TEXT
        );
        """)
        rows = []
        base = 30 * 86_400_000
        for tf, delta in (("1h", 3_600_000), ("4h", 14_400_000), ("1d", 86_400_000)):
            rows.append(("bybit", "coin-a", "AAA", "AAAUSDT", tf, base,
                         10.0, 11.0, 9.0, 10.5, 1000.0, base + delta))
        rows.append(("kucoin", "coin-a", "AAA", "AAAUSDT", "1h", base,
                     10.0, 11.0, 9.0, 10.5, 1000.0, base))
        con.executemany("INSERT INTO market_ohlcv VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", rows)
        con.execute("INSERT INTO prelisting_flatline VALUES ('bybit','coin-a','AAA','1d',0,10,10,1,'synthetic')")


def test_bybit_archive_is_filtered_and_read_only(tmp_path):
    db = tmp_path / "bybit.sqlite3"
    make_archive(db)
    before = db.read_bytes()
    result = audit_bybit_archive(db, now_ms=10_000_000_000)
    assert result["status"] == "CANDLE_ARCHIVE_READY"
    assert result["bybit_rows"] == 3
    assert result["non_bybit_rows_excluded"] == 1
    assert result["candle_archive_ready_coin_count"] == 1
    assert result["coins"][0]["full_radar_training_eligible"] is False
    assert result["prelisting_flatline_audit_only_not_training_data"]["synthetic_rows"] == 1
    assert db.read_bytes() == before


def test_invalid_candle_blocks_coin_from_archive_ready_list(tmp_path):
    db = tmp_path / "bad.sqlite3"
    make_archive(db)
    with sqlite3.connect(db) as con:
        con.execute("UPDATE market_ohlcv SET high=8 WHERE timeframe='4h'")
    result = audit_bybit_archive(db, now_ms=10_000_000_000)
    assert result["candle_archive_ready_coin_count"] == 0
    assert result["coins"][0]["candle_archive_ready"] is False


def test_radar_scorer_smoke_test_uses_module_contract(tmp_path):
    root = tmp_path / "app"
    backend = root / "backend"
    backend.mkdir(parents=True)
    (backend / "storm_profit_ranking.py").write_text('''
METHOD_VERSION = "fixture-v1"
WEIGHTS = {"structure_timing": .2, "directional_flow": .2, "market_alignment": .2,
           "liquidity_data_quality": .1, "live_microstructure": .1, "historical_net_edge": .2}
def score_profit_focus_candidate(item):
    return {"components": {k: 50 for k in WEIGHTS}, "score": 50, "coverage": .5,
            "status": "INSUFFICIENT_EVIDENCE", "read_only": True, "real_orders_enabled": False}
''', encoding="utf-8")
    (backend / "storm_continuous_learning.py").write_text('''
HORIZONS = {"4h": 1, "24h": 2}
MIN_TOTAL_SAMPLES = 100
MIN_TRAIN_SAMPLES = 70
MIN_HOLDOUT_SAMPLES = 30
MIN_TRAIN_PER_CLASS = 15
MIN_HOLDOUT_PER_CLASS = 8
MIN_UNIQUE_SYMBOLS_PER_SPLIT = 10
RADAR_PRIORITY_MIN_HOLDOUT_SAMPLES = 80
RADAR_PRIORITY_MIN_TOP_SAMPLES = 20
''', encoding="utf-8")
    (backend / "storm_profit_validation.py").write_text("# fixture\n", encoding="utf-8")
    result = smoke_test_real_radar(root)
    assert result["status"] == "PASS"
    assert result["smoke_test_only"] is True
    assert result["existing_main_app_trainer_contract"]["MIN_TOTAL_SAMPLES"] == "100"


def test_unaligned_timestamp_blocks_coin_from_archive_candidates(tmp_path):
    db = tmp_path / "unaligned.sqlite3"
    make_archive(db)
    with sqlite3.connect(db) as con:
        con.execute("INSERT INTO market_ohlcv VALUES ('bybit','coin-a','AAA','AAAUSDT','1h',?,?,?,?,?,?,?)",
                    (30 * 86_400_000 + 1, 10.0, 11.0, 9.0, 10.5, 1000.0, 30 * 86_400_000))
    result = audit_bybit_archive(db, now_ms=10_000_000_000)
    assert result["candle_archive_ready_coin_count"] == 0
    assert result["coins"][0]["timeframes"]["1h"]["unaligned_rows"] == 1


def test_main_app_scorer_missing_is_a_hard_preflight_stop(tmp_path):
    db = tmp_path / "bybit.sqlite3"
    make_archive(db)
    app = tmp_path / "app"
    app.mkdir()
    args = argparse.Namespace(
        ohlcv_db=db, radar_db=None, main_app_root=app,
        output_dir=tmp_path / "reports",
    )
    report, code = run(args)
    assert code == 3
    assert report["real_radar_integration"]["status"] == "BLOCKED_SOURCE_FILES_MISSING"
    assert report["full_radar_historical_training_ready"] is False