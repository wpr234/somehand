"""Pure offline tests for the INSPIRE left-only bridge."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from somehand.inspire_offline import (
    BridgeStatus,
    DEFAULT_SYNTHETIC_LEFT_INPUTS,
    FakeInspireCommandSink,
    InspireLeftOnlyCommand,
    InspireLeftOfflineBridge,
    LEFT_JOINT_NAMES,
    LeftHandTarget,
    LeftOnlyGuardError,
    SyntheticLeftTargetSource,
    build_inspire_left_only_command,
)


def test_synthetic_source_contains_required_inputs():
    targets = list(SyntheticLeftTargetSource())

    assert [target.values for target in targets] == list(DEFAULT_SYNTHETIC_LEFT_INPUTS)
    assert [target.values for target in targets] == [
        (1.0, 1.0, 1.0, 1.0, 1.0, 1.0),
        (0.0, 0.0, 0.0, 0.0, 0.0, 0.0),
        (0.1, 0.2, 0.3, 0.4, 0.5, 0.6),
    ]
    for target in targets:
        command = build_inspire_left_only_command(target, left_only_enabled=True)
        assert command.values[6:12] == target.values


def test_left_joint_order_is_fixed_and_preserved_at_indices_6_through_11():
    target = LeftHandTarget.from_sequence([0.1, 0.2, 0.3, 0.4, 0.5, 0.6])

    command = build_inspire_left_only_command(target, left_only_enabled=True)

    assert LEFT_JOINT_NAMES == (
        "pinky",
        "ring",
        "middle",
        "index",
        "thumb_bend",
        "thumb_rotation",
    )
    assert command.values[:6] == (0.0,) * 6
    assert command.values[6:12] == target.values
    assert isinstance(command.values, tuple)
    assert len(command.values) == 12
    assert command.left_values == (0.1, 0.2, 0.3, 0.4, 0.5, 0.6)
    assert command.left_only is True
    with pytest.raises(AttributeError):
        setattr(command, "values", (0.0,) * 12)


@pytest.mark.parametrize("values", ([0.0] * 5, [0.0] * 7))
def test_target_rejects_wrong_length(values):
    with pytest.raises(ValueError, match="exactly 6"):
        LeftHandTarget.from_sequence(values)


@pytest.mark.parametrize(
    "bad_value",
    [float("nan"), float("inf"), float("-inf")],
    ids=["nan", "positive-infinity", "negative-infinity"],
)
def test_target_rejects_any_non_finite_value(bad_value):
    values = [0.1, 0.2, bad_value, 0.4, 0.5, 0.6]

    with pytest.raises(ValueError, match="finite"):
        LeftHandTarget.from_sequence(values)


def test_target_clamps_finite_values_in_floating_point_domain():
    target = LeftHandTarget.from_sequence([-2, -0.1, 0.25, 0.75, 1.1, 9])

    assert target.values == (0.0, 0.0, 0.25, 0.75, 1.0, 1.0)
    assert all(isinstance(value, float) for value in target.values)


def test_mapping_rejects_when_left_only_guard_is_not_enabled():
    target = LeftHandTarget.from_sequence([0.5] * 6)

    with pytest.raises(LeftOnlyGuardError, match="left-only guard"):
        build_inspire_left_only_command(target)
    with pytest.raises(LeftOnlyGuardError, match="left-only guard"):
        build_inspire_left_only_command(target, left_only_enabled=False)


def test_public_command_type_cannot_bypass_left_only_guard():
    sink = FakeInspireCommandSink()

    with pytest.raises(TypeError, match="Protocols cannot be instantiated"):
        command = InspireLeftOnlyCommand(values=(0.0,) * 12)
        sink.send(command, timestamp=1.0)

    assert sink.command_count == 0
    assert sink.last_command is None


def test_bridge_records_rejected_whole_input_without_sending():
    sink = FakeInspireCommandSink()
    bridge = InspireLeftOfflineBridge(sink, timeout_s=0.5, left_only_enabled=True)

    result = bridge.submit([0.0, 0.0, float("nan"), 0.0, 0.0, 0.0], timestamp=1.0)

    assert result.status is BridgeStatus.REJECTED
    assert sink.command_count == 0
    assert sink.last_command is None
    assert sink.last_command_timestamp is None
    assert sink.rejection_reason is not None
    assert "finite" in sink.rejection_reason
    assert sink.rejection_timestamp == 1.0


def test_bridge_guard_rejection_is_recorded_by_fake_sink():
    sink = FakeInspireCommandSink()
    bridge = InspireLeftOfflineBridge(sink, timeout_s=0.5)

    result = bridge.submit([0.5] * 6, timestamp=1.0)

    assert result.status is BridgeStatus.REJECTED
    assert sink.command_count == 0
    assert sink.rejection_reason == "left-only guard must be explicitly enabled"


def test_timeout_returns_no_new_command_and_does_not_send_a_fallback():
    sink = FakeInspireCommandSink()
    bridge = InspireLeftOfflineBridge(sink, timeout_s=0.5, left_only_enabled=True)
    first = bridge.submit([0.25] * 6, timestamp=10.0)
    command_before_timeout = sink.last_command

    result = bridge.check_timeout(timestamp=10.5)

    assert first.status is BridgeStatus.SENT
    assert result.status is BridgeStatus.NO_NEW_COMMAND
    assert result.command is None
    assert result.reason == "input timeout"
    assert sink.command_count == 1
    assert sink.last_command is command_before_timeout
    assert sink.last_command_timestamp == 10.0
    assert sink.rejection_reason is None


def test_first_valid_input_after_timeout_resumes_output():
    sink = FakeInspireCommandSink()
    bridge = InspireLeftOfflineBridge(sink, timeout_s=0.5, left_only_enabled=True)
    bridge.submit([1.0] * 6, timestamp=1.0)
    bridge.check_timeout(timestamp=2.0)

    recovered = bridge.submit([0.1, 0.2, 0.3, 0.4, 0.5, 0.6], timestamp=2.1)

    assert recovered.status is BridgeStatus.SENT
    assert recovered.command is sink.last_command
    assert sink.command_count == 2
    assert sink.last_command is not None
    assert sink.last_command.values[6:12] == (0.1, 0.2, 0.3, 0.4, 0.5, 0.6)
    assert sink.last_command_timestamp == 2.1


def test_fake_sink_module_has_only_safe_standard_and_domain_imports():
    source_path = (
        Path(__file__).resolve().parents[1]
        / "src"
        / "somehand"
        / "infrastructure"
        / "inspire_fake_sink.py"
    )
    tree = ast.parse(source_path.read_text(encoding="utf-8"))
    imported_roots = {
        alias.name.split(".", maxsplit=1)[0]
        for node in ast.walk(tree)
        if isinstance(node, ast.Import)
        for alias in node.names
    }
    imported_roots.update(
        node.module.split(".", maxsplit=1)[0]
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.module is not None
    )

    assert imported_roots == {"__future__", "dataclasses", "somehand"}
