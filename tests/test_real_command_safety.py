"""Tests for real-hand command safety without hardware access."""

from __future__ import annotations

import numpy as np
import pytest

from somehand.domain import HandCommand
from somehand.infrastructure.controllers.real_command_safety import (
    RealCommandSafetyError,
    RealCommandSafetyPolicy,
)


def _policy() -> RealCommandSafetyPolicy:
    return RealCommandSafetyPolicy(
        expected_nq=3,
        expected_hand_model="revo2_right",
        expected_hand_side="right",
        max_command_age_s=0.5,
        max_step_rad=0.05,
    )


def _command(
    target: list[float],
    *,
    model: str = "revo2_right",
    side: str = "right",
    timestamp: float = 9.9,
    sequence_id: int = 1,
) -> HandCommand:
    return HandCommand(
        target_qpos_rad=np.asarray(target, dtype=np.float64),
        hand_model=model,
        hand_side=side,
        timestamp=timestamp,
        sequence_id=sequence_id,
    )


def test_policy_requires_measured_state_seed() -> None:
    policy = _policy()

    with pytest.raises(
        RealCommandSafetyError,
        match="has not been seeded",
    ):
        policy.prepare(
            _command([0.1, 0.2, 0.3]),
            now=10.0,
        )


@pytest.mark.parametrize(
    ("model", "side", "message"),
    [
        ("wrong_model", "right", "Hand model mismatch"),
        ("revo2_right", "left", "Hand side mismatch"),
    ],
)
def test_policy_rejects_identity_mismatch(
    model: str,
    side: str,
    message: str,
) -> None:
    policy = _policy()
    policy.seed_from_measured_qpos(np.zeros(3))

    with pytest.raises(RealCommandSafetyError, match=message):
        policy.prepare(
            _command(
                [0.1, 0.2, 0.3],
                model=model,
                side=side,
            ),
            now=10.0,
        )


def test_policy_rejects_wrong_shape() -> None:
    policy = _policy()
    policy.seed_from_measured_qpos(np.zeros(3))

    with pytest.raises(
        RealCommandSafetyError,
        match="must have shape",
    ):
        policy.prepare(
            _command([0.1, 0.2]),
            now=10.0,
        )


@pytest.mark.parametrize(
    "target",
    [
        [float("nan"), 0.0, 0.0],
        [float("inf"), 0.0, 0.0],
        [float("-inf"), 0.0, 0.0],
    ],
)
def test_policy_rejects_nonfinite_targets(
    target: list[float],
) -> None:
    policy = _policy()
    policy.seed_from_measured_qpos(np.zeros(3))

    with pytest.raises(
        RealCommandSafetyError,
        match="contains NaN or Inf",
    ):
        policy.prepare(
            _command(target),
            now=10.0,
        )


def test_policy_rejects_stale_command() -> None:
    policy = _policy()
    policy.seed_from_measured_qpos(np.zeros(3))

    with pytest.raises(
        RealCommandSafetyError,
        match="Command is stale",
    ):
        policy.prepare(
            _command(
                [0.1, 0.2, 0.3],
                timestamp=9.0,
            ),
            now=10.0,
        )


def test_policy_rejects_nonincreasing_sequence() -> None:
    policy = _policy()
    policy.seed_from_measured_qpos(np.zeros(3))

    policy.prepare(
        _command(
            [0.01, 0.02, 0.03],
            sequence_id=2,
        ),
        now=10.0,
    )

    with pytest.raises(
        RealCommandSafetyError,
        match="not strictly increasing",
    ):
        policy.prepare(
            _command(
                [0.02, 0.03, 0.04],
                sequence_id=2,
            ),
            now=10.0,
        )


def test_policy_limits_each_command_step() -> None:
    policy = _policy()
    policy.seed_from_measured_qpos(np.zeros(3))

    original_target = np.asarray(
        [1.0, -1.0, 0.02],
        dtype=np.float64,
    )
    command = HandCommand(
        target_qpos_rad=original_target.copy(),
        hand_model="revo2_right",
        hand_side="right",
        timestamp=9.9,
        sequence_id=1,
    )

    first = policy.prepare(command, now=10.0)

    np.testing.assert_allclose(
        first,
        [0.05, -0.05, 0.02],
    )
    np.testing.assert_allclose(
        command.target_qpos_rad,
        original_target,
    )

    second = policy.prepare(
        _command(
            [1.0, -1.0, 0.02],
            sequence_id=2,
        ),
        now=10.0,
    )

    np.testing.assert_allclose(
        second,
        [0.10, -0.10, 0.02],
    )


def test_reset_requires_new_measured_seed() -> None:
    policy = _policy()
    policy.seed_from_measured_qpos(np.zeros(3))

    assert policy.is_seeded is True

    policy.reset()

    assert policy.is_seeded is False

    with pytest.raises(
        RealCommandSafetyError,
        match="has not been seeded",
    ):
        policy.prepare(
            _command([0.1, 0.2, 0.3]),
            now=10.0,
        )
