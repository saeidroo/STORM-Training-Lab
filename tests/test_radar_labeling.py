from training.labeling import (
    profitability_label,
    major_move_label,
    intrabar_barrier_result,
)


def test_profitability_is_net_directional_and_keeps_flat_separate():
    assert profitability_label(0.4) == 1
    assert profitability_label(-0.2) == -1
    assert profitability_label(0.0) == 0
    assert profitability_label(None) is None
    assert profitability_label(1.0, ambiguous=True) is None


def test_major_move_thresholds_and_adverse_reference():
    assert major_move_label(10.0, "1h") == 1
    assert major_move_label(-2.0, "1h") == -1
    assert major_move_label(9.99, "1h") == 0
    assert major_move_label(None, "1h") is None


def test_same_bar_double_touch_is_ambiguous_without_intrabar_order():
    assert intrabar_barrier_result(
        target_touched=True, adverse_touched=True, ordering_known=False
    ) == "ambiguous"
    assert intrabar_barrier_result(
        target_touched=True, adverse_touched=True, ordering_known=True, target_first=True
    ) == "target"


def test_unknown_horizon_is_rejected():
    try:
        major_move_label(2.0, "2h")
    except ValueError:
        return
    raise AssertionError("unknown horizon must fail closed")
