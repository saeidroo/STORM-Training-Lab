from training.labeler import directional_net_return, label_outcome


def test_profitability_uses_direction_and_cost():
    assert directional_net_return(3.0, "up", 0.5) == 2.5
    assert directional_net_return(3.0, "down", 0.5) == -3.5


def test_labels_major_move_and_adverse_failure():
    result = label_outcome(horizon="1h", direction="up", net_directional_return_pct=12,
                           round_trip_cost_pct=0.5, due_ts=100, resolved_ts=101, result="resolved")
    assert result["y_profitability"] == 1
    assert result["y_major_move"] == 1
    assert result["adverse_failure"] == 0


def test_adverse_is_fake_even_when_not_major():
    result = label_outcome(horizon="4h", direction="up", net_directional_return_pct=-2,
                           round_trip_cost_pct=0.5, due_ts=100, resolved_ts=101, result="resolved")
    assert result["adverse_failure"] == 1
    assert result["stage3_result"] == "fake"


def test_late_and_unresolved_are_not_trainable():
    for status in ("late_observation", "pending", "missing"):
        result = label_outcome(horizon="24h", direction="up", net_directional_return_pct=5,
                               due_ts=100, resolved_ts=101, result=status)
        assert result["trainable"] is False
    result = label_outcome(horizon="24h", direction="up", net_directional_return_pct=5,
                           due_ts=100, resolved_ts=None, result=None)
    assert result["trainable"] is False


def test_invalid_direction_cost_and_resolve_time_are_rejected():
    assert not label_outcome(horizon="1h", direction="sideways", net_directional_return_pct=1,
                             due_ts=1, resolved_ts=2)["trainable"]
    assert not label_outcome(horizon="1h", direction="up", raw_return_pct=2,
                             round_trip_cost_pct=-1, due_ts=1, resolved_ts=2)["trainable"]
    assert not label_outcome(horizon="1h", direction="up", net_directional_return_pct=1,
                             due_ts=2, resolved_ts=1)["trainable"]


def test_missing_cost_is_rejected_even_if_net_is_stored():
    result = label_outcome(horizon="1h", direction="up", net_directional_return_pct=3,
                           round_trip_cost_pct=None, due_ts=1, resolved_ts=2, result="resolved")
    assert result["trainable"] is False
    assert result["reason"] == "invalid_or_missing_cost"
