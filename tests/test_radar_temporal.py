import pytest

from training.radar_temporal import build_temporal_split, assert_no_temporal_leakage


def test_purges_train_labels_crossing_validation_boundary():
    rows = [
        {"observed_ts": 10, "label_end_ts": 19},
        {"observed_ts": 20, "label_end_ts": 29},
        {"observed_ts": 30, "label_end_ts": 39},
        {"observed_ts": 40, "label_end_ts": 49},
        {"observed_ts": 50, "label_end_ts": 59},
        {"observed_ts": 60, "label_end_ts": 69},
    ]
    split = build_temporal_split(
        rows, validation_start_ts=30, test_start_ts=50, test_end_ts=80,
        embargo_seconds=5,
    )
    assert split.train == (0,)
    assert split.purged_train == (1,)
    assert split.validation == (2,)
    assert split.purged_validation == (3,)
    assert split.test == (4, 5)
    assert_no_temporal_leakage(
        rows, split, validation_start_ts=30, test_start_ts=50,
        test_end_ts=80, embargo_seconds=5,
    )


def test_rejects_invalid_split_boundaries():
    with pytest.raises(ValueError):
        build_temporal_split([], validation_start_ts=50, test_start_ts=40, test_end_ts=80)


def test_rejects_negative_embargo():
    with pytest.raises(ValueError):
        build_temporal_split([], validation_start_ts=10, test_start_ts=20, test_end_ts=30,
                             embargo_seconds=-1)


def test_drops_missing_or_reversed_label_intervals():
    rows = [
        {"observed_ts": 10, "label_end_ts": 9},
        {"observed_ts": 10},
        {"observed_ts": 10, "label_end_ts": 15},
    ]
    split = build_temporal_split(
        rows, validation_start_ts=20, test_start_ts=30, test_end_ts=40
    )
    assert split.train == (2,)
