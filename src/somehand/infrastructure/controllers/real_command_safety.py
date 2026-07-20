"""Pure software safety checks for commands bound for real robot hands.

This module performs no SDK import, device access, CAN access, Modbus
access, or hardware output.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from somehand.domain import HandCommand, normalize_hand_side


class RealCommandSafetyError(ValueError):
    """Raised when a real-hand command fails a safety requirement."""


@dataclass(slots=True)
class RealCommandSafetyPolicy:
    """Validate and rate-limit commands before a real backend may use them.

    The policy must first be seeded from a measured robot-hand state.
    This prevents the first mocap target from being sent as an
    uncontrolled position jump.
    """

    expected_nq: int
    expected_hand_model: str
    expected_hand_side: str
    max_command_age_s: float
    max_step_rad: float

    _last_qpos: np.ndarray | None = field(
        default=None,
        init=False,
        repr=False,
    )
    _last_sequence_id: int | None = field(
        default=None,
        init=False,
        repr=False,
    )

    def __post_init__(self) -> None:
        if self.expected_nq <= 0:
            raise ValueError("expected_nq must be > 0")

        self.expected_hand_model = self.expected_hand_model.strip()
        if not self.expected_hand_model:
            raise ValueError("expected_hand_model must not be empty")

        self.expected_hand_side = normalize_hand_side(
            self.expected_hand_side
        )

        if (
            not np.isfinite(self.max_command_age_s)
            or self.max_command_age_s <= 0.0
        ):
            raise ValueError("max_command_age_s must be finite and > 0")

        if (
            not np.isfinite(self.max_step_rad)
            or self.max_step_rad <= 0.0
        ):
            raise ValueError("max_step_rad must be finite and > 0")

    @property
    def is_seeded(self) -> bool:
        """Whether an initial measured robot state has been supplied."""
        return self._last_qpos is not None

    def seed_from_measured_qpos(
        self,
        measured_qpos_rad: np.ndarray,
    ) -> None:
        """Initialize the limiter from an actual measured robot pose."""
        values = self._validate_vector(
            measured_qpos_rad,
            label="measured_qpos_rad",
        )
        self._last_qpos = values.copy()
        self._last_sequence_id = None

    def reset(self) -> None:
        """Disarm the policy and forget prior state."""
        self._last_qpos = None
        self._last_sequence_id = None

    def prepare(
        self,
        command: HandCommand,
        *,
        now: float,
    ) -> np.ndarray:
        """Validate a command and return a per-step limited target."""
        if command.hand_model != self.expected_hand_model:
            raise RealCommandSafetyError(
                "Hand model mismatch: "
                f"expected {self.expected_hand_model!r}, "
                f"got {command.hand_model!r}"
            )

        command_side = normalize_hand_side(command.hand_side)
        if command_side != self.expected_hand_side:
            raise RealCommandSafetyError(
                "Hand side mismatch: "
                f"expected {self.expected_hand_side!r}, "
                f"got {command_side!r}"
            )

        target = self._validate_vector(
            command.target_qpos_rad,
            label="target_qpos_rad",
        )

        timestamp = float(command.timestamp)
        current_time = float(now)

        if not np.isfinite(timestamp) or not np.isfinite(current_time):
            raise RealCommandSafetyError(
                "Command timestamps must be finite"
            )

        age_s = current_time - timestamp

        if age_s < -0.05:
            raise RealCommandSafetyError(
                f"Command timestamp is in the future: age={age_s:.6f}s"
            )

        if age_s > self.max_command_age_s:
            raise RealCommandSafetyError(
                "Command is stale: "
                f"age={age_s:.6f}s, "
                f"limit={self.max_command_age_s:.6f}s"
            )

        sequence_id = int(command.sequence_id)
        if (
            self._last_sequence_id is not None
            and sequence_id <= self._last_sequence_id
        ):
            raise RealCommandSafetyError(
                "Command sequence is not strictly increasing: "
                f"previous={self._last_sequence_id}, "
                f"current={sequence_id}"
            )

        if self._last_qpos is None:
            raise RealCommandSafetyError(
                "Safety policy has not been seeded from a measured "
                "robot-hand state"
            )

        delta = target - self._last_qpos
        limited_delta = np.clip(
            delta,
            -self.max_step_rad,
            self.max_step_rad,
        )
        safe_target = self._last_qpos + limited_delta

        self._last_qpos = safe_target.copy()
        self._last_sequence_id = sequence_id

        return safe_target.copy()

    def _validate_vector(
        self,
        values: np.ndarray,
        *,
        label: str,
    ) -> np.ndarray:
        array = np.asarray(values, dtype=np.float64)

        expected_shape = (self.expected_nq,)
        if array.shape != expected_shape:
            raise RealCommandSafetyError(
                f"{label} must have shape {expected_shape}, "
                f"got {array.shape}"
            )

        if not np.all(np.isfinite(array)):
            raise RealCommandSafetyError(
                f"{label} contains NaN or Inf"
            )

        return array
