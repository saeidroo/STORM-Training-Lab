"""Leakage-resistant temporal split helpers for Radar training."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Mapping, Any


@dataclass(frozen=True)
class TemporalSplit:
    train: tuple[int, ...]
    validation: tuple[int, ...]
    test: tuple[int, ...]
    purged_train: tuple[int, ...]
    purged_validation: tuple[int, ...]


def build_temporal_split(
    rows: Iterable[Mapping[str, Any]],
    *,
    validation_start_ts: float,
    test_start_ts: float,
    test_end_ts: float,
    embargo_seconds: float = 0.0,
) -> TemporalSplit:
    """Split chronologically and purge labels crossing split boundaries.

    Each row must carry observed_ts and label_end_ts. Features are point-in-time
    at observed_ts; label_end_ts is the last timestamp used to determine its
    outcome. Rows with missing or reversed timestamps are excluded.
    """
    if not (validation_start_ts < test_start_ts < test_end_ts):
        raise ValueError("split boundaries must be strictly increasing")
    if embargo_seconds < 0:
        raise ValueError("embargo_seconds cannot be negative")

    train: list[int] = []
    validation: list[int] = []
    test: list[int] = []
    purged_train: list[int] = []
    purged_validation: list[int] = []

    for idx, row in enumerate(rows):
        try:
            observed = float(row["observed_ts"])
            label_end = float(row["label_end_ts"])
        except (KeyError, TypeError, ValueError):
            continue
        if label_end < observed:
            continue

        if observed < validation_start_ts:
            if label_end < validation_start_ts - embargo_seconds:
                train.append(idx)
            else:
                purged_train.append(idx)
        elif validation_start_ts <= observed < test_start_ts:
            if label_end < test_start_ts - embargo_seconds:
                validation.append(idx)
            else:
                purged_validation.append(idx)
        elif test_start_ts <= observed < test_end_ts:
            # A test row is usable only after its own label matured by test_end.
            if label_end < test_end_ts:
                test.append(idx)

    return TemporalSplit(
        train=tuple(train),
        validation=tuple(validation),
        test=tuple(test),
        purged_train=tuple(purged_train),
        purged_validation=tuple(purged_validation),
    )


def assert_no_temporal_leakage(
    rows: Iterable[Mapping[str, Any]],
    split: TemporalSplit,
    *,
    validation_start_ts: float,
    test_start_ts: float,
    test_end_ts: float,
    embargo_seconds: float = 0.0,
) -> None:
    materialized = list(rows)
    for idx in split.train:
        row = materialized[idx]
        assert float(row["observed_ts"]) < validation_start_ts
        assert float(row["label_end_ts"]) < validation_start_ts - embargo_seconds
    for idx in split.validation:
        row = materialized[idx]
        assert validation_start_ts <= float(row["observed_ts"]) < test_start_ts
        assert float(row["label_end_ts"]) < test_start_ts - embargo_seconds
    for idx in split.test:
        row = materialized[idx]
        assert test_start_ts <= float(row["observed_ts"]) < test_end_ts
        assert float(row["label_end_ts"]) < test_end_ts
