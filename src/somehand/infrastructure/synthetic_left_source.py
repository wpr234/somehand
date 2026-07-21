"""Deterministic synthetic q6 inputs for offline validation."""

from __future__ import annotations

from collections.abc import Iterable, Iterator

from somehand.domain.inspire_left import LeftHandTarget


DEFAULT_SYNTHETIC_LEFT_INPUTS = (
    (1.0, 1.0, 1.0, 1.0, 1.0, 1.0),
    (0.0, 0.0, 0.0, 0.0, 0.0, 0.0),
    (0.1, 0.2, 0.3, 0.4, 0.5, 0.6),
)


class SyntheticLeftTargetSource:
    """Replay a finite sequence of validated left-hand targets in memory."""

    def __init__(
        self,
        inputs: Iterable[Iterable[object]] = DEFAULT_SYNTHETIC_LEFT_INPUTS,
    ):
        self._targets = tuple(LeftHandTarget.from_sequence(values) for values in inputs)

    def __iter__(self) -> Iterator[LeftHandTarget]:
        return iter(self._targets)
