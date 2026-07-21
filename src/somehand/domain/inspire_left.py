"""Pure domain types for the offline INSPIRE left-hand bridge."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
import math
from typing import Iterable, Protocol


LEFT_JOINT_NAMES = (
    "pinky",
    "ring",
    "middle",
    "index",
    "thumb_bend",
    "thumb_rotation",
)
INSPIRE_COMMAND_SIZE = 12
INSPIRE_LEFT_START_INDEX = 6
INSPIRE_LEFT_STOP_INDEX = 12
INSPIRE_UNUSED_PLACEHOLDER = 0.0


def _finite_float(value: object, *, label: str) -> float:
    if isinstance(value, (str, bytes, bool)):
        raise ValueError(f"{label} must be a finite number")
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{label} must be a finite number") from exc
    if not math.isfinite(result):
        raise ValueError(f"{label} must be finite")
    return result


def _clamp_unit(value: float) -> float:
    return min(1.0, max(0.0, value))


@dataclass(frozen=True, slots=True)
class LeftHandTarget:
    """Validated normalized q6 target in the fixed somehand left-hand order."""

    pinky: float
    ring: float
    middle: float
    index: float
    thumb_bend: float
    thumb_rotation: float

    def __post_init__(self) -> None:
        for name in LEFT_JOINT_NAMES:
            value = _finite_float(getattr(self, name), label=name)
            object.__setattr__(self, name, _clamp_unit(value))

    @classmethod
    def from_sequence(cls, values: Iterable[object]) -> LeftHandTarget:
        """Validate an entire q6 input before constructing a target."""

        try:
            items = tuple(values)
        except TypeError as exc:
            raise ValueError("left-hand target must contain exactly 6 values") from exc
        if len(items) != len(LEFT_JOINT_NAMES):
            raise ValueError("left-hand target must contain exactly 6 values")
        return cls(*items)

    @property
    def values(self) -> tuple[float, float, float, float, float, float]:
        return (
            self.pinky,
            self.ring,
            self.middle,
            self.index,
            self.thumb_bend,
            self.thumb_rotation,
        )


class InspireLeftOnlyCommand(Protocol):
    """Read-only public shape of a factory-created left-only command."""

    @property
    def values(self) -> tuple[float, ...]: ...

    @property
    def left_only(self) -> bool: ...

    @property
    def left_values(self) -> tuple[float, ...]: ...


_COMMAND_CONSTRUCTION_TOKEN = object()


@dataclass(frozen=True, slots=True, init=False)
class _InspireLeftOnlyCommand:
    """Internal immutable command created only by the guarded factory."""

    values: tuple[float, ...]
    left_only: bool = field(default=True, init=False)

    def __new__(
        cls,
        construction_token: object = None,
    ) -> _InspireLeftOnlyCommand:
        if construction_token is not _COMMAND_CONSTRUCTION_TOKEN:
            raise TypeError(
                "INSPIRE left-only commands must be created by the guarded factory"
            )
        return object.__new__(cls)

    def __init__(self, construction_token: object = None) -> None:
        del construction_token

    @classmethod
    def _create(
        cls,
        values: tuple[float, ...],
        *,
        construction_token: object,
    ) -> _InspireLeftOnlyCommand:
        if construction_token is not _COMMAND_CONSTRUCTION_TOKEN:
            raise TypeError(
                "INSPIRE left-only commands must be created by the guarded factory"
            )
        if len(values) != INSPIRE_COMMAND_SIZE:
            raise ValueError("INSPIRE offline command must contain exactly 12 values")
        normalized = tuple(
            _finite_float(value, label=f"command[{index}]")
            for index, value in enumerate(values)
        )
        if normalized[:INSPIRE_LEFT_START_INDEX] != (
            INSPIRE_UNUSED_PLACEHOLDER,
        ) * INSPIRE_LEFT_START_INDEX:
            raise ValueError("INSPIRE indices 0..5 must remain offline placeholders")
        left_values = normalized[INSPIRE_LEFT_START_INDEX:INSPIRE_LEFT_STOP_INDEX]
        if any(value < 0.0 or value > 1.0 for value in left_values):
            raise ValueError("INSPIRE left values must be within [0, 1]")

        command = cls(_COMMAND_CONSTRUCTION_TOKEN)
        object.__setattr__(command, "values", normalized)
        object.__setattr__(command, "left_only", True)
        return command

    @property
    def left_values(self) -> tuple[float, ...]:
        return self.values[INSPIRE_LEFT_START_INDEX:INSPIRE_LEFT_STOP_INDEX]


class LeftOnlyGuardError(ValueError):
    """Raised when generation is attempted without the left-only guard."""


def build_inspire_left_only_command(
    target: LeftHandTarget,
    *,
    left_only_enabled: bool = False,
) -> InspireLeftOnlyCommand:
    """Map q6 into offline left indices, requiring an explicit safety guard."""

    if left_only_enabled is not True:
        raise LeftOnlyGuardError("left-only guard must be explicitly enabled")
    placeholders = (INSPIRE_UNUSED_PLACEHOLDER,) * INSPIRE_LEFT_START_INDEX
    return _InspireLeftOnlyCommand._create(
        placeholders + target.values,
        construction_token=_COMMAND_CONSTRUCTION_TOKEN,
    )


class BridgeStatus(str, Enum):
    SENT = "sent"
    REJECTED = "rejected"
    NO_NEW_COMMAND = "no_new_command"


@dataclass(frozen=True, slots=True)
class BridgeResult:
    status: BridgeStatus
    command: InspireLeftOnlyCommand | None = None
    reason: str | None = None


class InspireCommandSink(Protocol):
    """Output boundary for offline INSPIRE command consumers."""

    def send(self, command: InspireLeftOnlyCommand, *, timestamp: float) -> None: ...

    def record_rejection(self, reason: str, *, timestamp: float) -> None: ...
