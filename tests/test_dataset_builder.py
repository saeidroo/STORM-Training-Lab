import sqlite3

from training.dataset_builder import build_dataset


def make_db(path):
    con = sqlite3.connect(path)
    con.executescript("""
    CREATE TABLE scout_profit_focus_snapshots (
      id INTEGER PRIMARY KEY, sighting_id INTEGER, observed_ts REAL, symbol TEXT,
      direction TEXT, rank INTEGER, base_rank INTEGER, score REAL, coverage REAL,
      status TEXT, candidate_count INTEGER, components_json TEXT
    );
    CREATE TABLE scout_sightings (
      id INTEGER PRIMARY KEY, symbol TEXT, ts REAL, price REAL, score REAL,
      phase TEXT, direction TEXT, verified INTEGER, pattern TEXT, market_regime TEXT,
      feature_snapshot_json TEXT
    );
    CREATE TABLE scout_outcomes (
      id INTEGER PRIMARY KEY, sighting_id INTEGER, horizon TEXT, due_ts REAL,
      resolved_ts REAL, return_pct REAL, result TEXT, net_directional_return_pct REAL,
      round_trip_cost_pct REAL, cost_model_version TEXT
    );
    """)
    con.execute("INSERT INTO scout_sightings VALUES (1,'BTCUSDT',1000,100,80,'pump','up',1,'breakout','bull','{\"volume\":4,\"future_return_pct\":99}')")
    con.execute("INSERT INTO scout_profit_focus_snapshots VALUES (1,1,1000,'BTCUSDT','up',1,1,80,.7,'TOP_CANDIDATE',10,'{\"flow\":2}')")
    con.execute("INSERT INTO scout_outcomes VALUES (1,1,'24h',2000,2100,5,'resolved',4.5,.5,'v1')")
    con.commit()
    con.close()


def test_builds_joined_dataset_without_future_label_features(tmp_path):
    db = tmp_path / "storm.sqlite3"
    make_db(db)
    result = build_dataset(db, "24h")
    assert result["status"] == "ready"
    assert result["counts"]["included"] == 1
    row = result["rows"][0]
    assert row["y_profitability"] == 1
    assert row["net_return_pct"] == 4.5
    assert row["label_end_ts"] == 2100
    assert "future_return_pct" not in row["features"]["snapshot_features"]


def test_rejects_direction_mismatch_and_low_coverage(tmp_path):
    db = tmp_path / "storm.sqlite3"
    make_db(db)
    con = sqlite3.connect(db)
    con.execute("UPDATE scout_profit_focus_snapshots SET coverage=.2")
    con.commit()
    con.close()
    result = build_dataset(db, "24h")
    assert result["status"] == "not_ready"
    assert result["counts"]["rejected_coverage"] == 1


def test_database_is_read_only(tmp_path):
    db = tmp_path / "storm.sqlite3"
    make_db(db)
    before = db.read_bytes()
    build_dataset(db, "24h")
    assert db.read_bytes() == before


def test_cooldown_drops_repeated_symbol_direction(tmp_path):
    db = tmp_path / "storm.sqlite3"
    make_db(db)
    con = sqlite3.connect(db)
    con.execute("INSERT INTO scout_sightings VALUES (2,'BTCUSDT',1100,101,80,'pump','up',1,'breakout','bull','{}')")
    con.execute("INSERT INTO scout_profit_focus_snapshots VALUES (2,2,1100,'BTCUSDT','up',2,2,80,.7,'STRONG_WATCH',10,'{}')")
    con.execute("INSERT INTO scout_outcomes VALUES (2,2,'24h',2000,2100,5,'resolved',4.5,.5,'v1')")
    con.commit()
    con.close()
    result = build_dataset(db, "24h")
    assert result["counts"]["rejected_cooldown"] == 1
    assert result["counts"]["included"] == 1
