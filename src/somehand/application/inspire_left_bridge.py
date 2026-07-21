"""Offline orchestration for validated INSPIRE left-hand commands."""

from __future__ import annotations

from collections.abc import Iterable
import math

from somehand.domain.inspire_left import (
    BridgeResult,
    BridgeStatus,
    InspireCommandSink,
    LeftHandTarget,
    build_inspire_left_only_command,
)


class InspireLeftOfflineBridge:
    """Validate, map, and deliver left-only commands without transport I/O."""

    def __init__(
        self,
        sink: InspireCommandSink,
        *,
        timeout_s: float,
        left_only_enabled: bool = False,
    ):
        resolved_timeout = float(timeout_s)
        if not math.isfinite(resolved_timeout) or resolved_timeout <= 0.0:
            raise ValueError("timeout_s must be finite and > 0")
        self._sink = sink
        self._timeout_s = resolved_timeout
        self._left_only_enabled = left_only_enabled
        self._last_valid_input_at: float | None = None

    def submit(self, values: Iterable[object], *, timestamp: float) -> BridgeResult:
        """Validate and deliver one input, or reject the complete input."""

        resolved_timestamp = self._validate_timestamp(timestamp)
        try:
            target = LeftHandTarget.from_sequence(values)
            command = build_inspire_left_only_command(
                target,
                left_only_enabled=self._left_only_enabled,
            )
        except (TypeError, ValueError) as exc:
            reason = str(exc)
            self._sink.record_rejection(reason, timestamp=resolved_timestamp)
            return BridgeResult(status=BridgeStatus.REJECTED, reason=reason)

        self._sink.send(command, timestamp=resolved_timestamp)
        self._last_valid_input_at = resolved_timestamp
        return BridgeResult(status=BridgeStatus.SENT, command=command)

    def check_timeout(self, *, timestamp: float) -> BridgeResult:
        """Report absence of input without synthesizing any command."""

        resolved_timestamp = self._validate_timestamp(timestamp)
        if self._last_valid_input_at is None:
            reason = "no valid input"
        elif resolved_timestamp - self._last_valid_input_at >= self._timeout_s:
            reason = "input timeout"
        else:
            reason = None
        return BridgeResult(status=BridgeStatus.NO_NEW_COMMAND, reason=reason)

    @staticmethod
    def _validate_timestamp(timestamp: float) -> float:
        resolved = float(timestamp)
        if not math.isfinite(resolved):
            raise ValueError("timestamp must be finite")
        return resolved
