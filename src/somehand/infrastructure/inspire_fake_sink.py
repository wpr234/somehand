"""In-memory output sink for offline INSPIRE bridge validation."""

from __future__ import annotations

from dataclasses import dataclass

from somehand.domain.inspire_left import InspireLeftOnlyCommand


@dataclass(slots=True)
class FakeInspireCommandSink:
    """Record accepted commands and rejected attempts in process memory."""

    command_count: int = 0
    last_command: InspireLeftOnlyCommand | None = None
    last_command_timestamp: float | None = None
    rejection_reason: str | None = None
    rejection_timestamp: float | None = None

    def send(self, command: InspireLeftOnlyCommand, *, timestamp: float) -> None:
        self.command_count += 1
        self.last_command = command
        self.last_command_timestamp = timestamp

    def record_rejection(self, reason: str, *, timestamp: float) -> None:
        self.rejection_reason = reason
        self.rejection_timestamp = timestamp

