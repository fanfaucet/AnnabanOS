import pytest

from annaban_boundary.controls import (
    AcceptedState,
    InboundRecord,
    PolicyGate,
    TraversalLimits,
    bounded_traverse,
)


def policy(nodes=frozenset({"a", "b", "c"}), operations=frozenset({"read"})):
    return PolicyGate("policy-test-v1", operations, nodes)


def test_traversal_respects_allowlist_and_reports_blocked_nodes():
    result = bounded_traverse(
        {"a": ["b", "outside"], "b": ["c"]},
        "a",
        TraversalLimits(max_depth=3, max_nodes=10, max_edges=10),
        policy(),
    )
    assert result.visited == ("a", "b", "c")
    assert result.blocked_nodes == ("outside",)
    assert result.status == "review_required"
    assert result.policy_version == "policy-test-v1"


def test_operation_gate_fails_closed():
    result = bounded_traverse(
        {"a": ["b"]}, "a", TraversalLimits(), policy(operations=frozenset({"inspect"}))
    )
    assert result.status == "blocked"
    assert result.reason == "operation_not_permitted"
    assert result.visited == ()


def test_start_node_must_be_allowed():
    result = bounded_traverse(
        {"outside": ["a"]}, "outside", TraversalLimits(), policy()
    )
    assert result.status == "blocked"
    assert result.reason == "start_node_not_permitted"


def test_depth_and_edge_limits_are_enforced():
    result = bounded_traverse(
        {"a": ["b"], "b": ["c"]},
        "a",
        TraversalLimits(max_depth=1, max_nodes=10, max_edges=10),
        policy(),
    )
    assert result.visited == ("a", "b")
    assert result.truncated is True
    assert result.status == "review_required"

    edge_limited = bounded_traverse(
        {"a": ["b", "c"]},
        "a",
        TraversalLimits(max_depth=3, max_nodes=10, max_edges=1),
        policy(),
    )
    assert edge_limited.examined_edges == 1
    assert edge_limited.truncated is True


def test_accepted_state_is_immutable_and_transition_requires_human():
    state = AcceptedState.create(1, {"mode": "advisory"})
    with pytest.raises(TypeError):
        state.values["mode"] = "execute"
    with pytest.raises(PermissionError, match="human_authorization_required"):
        state.propose_transition(
            {"mode": "reviewed"}, expected_revision=1, human_authorized=False
        )
    changed = state.propose_transition(
        {"mode": "reviewed"}, expected_revision=1, human_authorized=True
    )
    assert state.values["mode"] == "advisory"
    assert changed.values["mode"] == "reviewed"
    assert changed.revision == 2


def test_transition_rejects_stale_revision():
    state = AcceptedState.create(2, {"x": 1})
    with pytest.raises(ValueError, match="revision_conflict"):
        state.propose_transition({"x": 2}, expected_revision=1, human_authorized=True)


def test_inbound_record_is_data_only_and_read_only():
    record = InboundRecord.receive("source-1", {"value": 7}, "fixture:test")
    assert record.payload["value"] == 7
    with pytest.raises(TypeError):
        record.payload["value"] = 8
    assert not hasattr(record, "execute")
    assert not hasattr(record, "command")
