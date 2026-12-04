import pytest

from training.dataset_builder import build_point_in_time_rows


def test_builds_only_matured_labels_and_keeps_pit_features():
    snapshots = [
        {"snapshot_id": "a", "observed_ts": 100, "symbol": "AAA",
         "features": {"rsi": {"value": 60, "available_ts": 99}}},
        {"snapshot_id": "b", "observed_ts": 200, "symbol": "BBB",
         "features": {"rsi": 50}},
    ]
    labels = {"a": {"label_end_ts": 160, "profitability": 1}}
    rows = build_point_in_time_rows(snapshots, labels)
    assert len(rows) == 1
    assert rows[0]["features"]["rsi"] == 60
    assert rows[0]["labels"]["profitability"] == 1


def test_rejects_feature_available_after_observation():
    snapshots = [{
        "snapshot_id": "a", "observed_ts": 100,
        "features": {"future_close": {"value": 10, "available_ts": 101}},
    }]
    labels = {"a": {"label_end_ts": 120}}
    with pytest.raises(ValueError, match="future feature"):
        build_point_in_time_rows(snapshots, labels)


def test_rejects_label_ending_before_observation():
    snapshots = [{"snapshot_id": "a", "observed_ts": 100, "features": {}}]
    labels = {"a": {"label_end_ts": 99}}
    with pytest.raises(ValueError, match="precedes"):
        build_point_in_time_rows(snapshots, labels)
