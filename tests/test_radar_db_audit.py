import sqlite3

from tools.radar_db_audit import audit


def test_audit_reads_database_without_mutating_it(tmp_path):
    db = tmp_path / "storm_learning.sqlite3"
    with sqlite3.connect(db) as con:
        con.executescript("""
        CREATE TABLE scout_sightings (
            id INTEGER PRIMARY KEY, symbol TEXT, ts REAL, price REAL,
            direction TEXT, feature_snapshot_json TEXT
        );
        CREATE TABLE scout_outcomes (
            id INTEGER PRIMARY KEY, sighting_id INTEGER, horizon TEXT,
            due_ts REAL, resolved_ts REAL, return_pct REAL, result TEXT
        );
        CREATE TABLE scout_profit_focus_snapshots (
            id INTEGER PRIMARY KEY, sighting_id INTEGER, observed_ts REAL,
            symbol TEXT, direction TEXT, rank INTEGER, score REAL,
            coverage REAL, status TEXT, components_json TEXT, blockers_json TEXT
        );
        INSERT INTO scout_sightings VALUES (1, 'AAAUSDT', 100, 10, 'up', '{}');
        INSERT INTO scout_outcomes VALUES (1, 1, '1h', 200, NULL, NULL, NULL);
        INSERT INTO scout_profit_focus_snapshots VALUES
            (1, 1, 100, 'AAAUSDT', 'up', 1, 55, 0.32, 'BLOCKED',
             '{"structure_timing":55,"directional_flow":null}',
             '["market_candle_not_verified"]');
        """)
    before = db.read_bytes()

    report = audit(db, now_ts=300)

    assert report["read_only"] is True
    assert report["tables"]["scout_sightings"] == 1
    assert report["snapshot_status"] == [{"status": "BLOCKED", "n": 1}]
    assert report["outcomes_by_horizon"]["1h"]["due"] == 1
    assert report["outcomes_by_horizon"]["1h"]["resolved"] == 0
    assert report["blockers"] == {"market_candle_not_verified": 1}
    assert db.read_bytes() == before
