"""Tests for calibrated MANUS bi-hand recording replay."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from somehand.cli import build_parser
from somehand.cli.commands import (
    _bihand_replay_engine_input_type,
)


def _args(**overrides):
    values = {
        "hand": "both",
        "backend": "viewer",
        "left_manus_calibration": "left.json",
        "right_manus_calibration": "right.json",
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def test_replay_parser_accepts_both_calibrations():
    args = build_parser().parse_args(
        [
            "replay",
            "--recording",
            "session.pkl",
            "--hand",
            "both",
            "--left-manus-calibration",
            "left.json",
            "--right-manus-calibration",
            "right.json",
        ]
    )

    assert args.left_manus_calibration == "left.json"
    assert args.right_manus_calibration == "right.json"


def test_generic_replay_remains_unchanged():
    args = _args(
        left_manus_calibration=None,
        right_manus_calibration=None,
    )

    assert (
        _bihand_replay_engine_input_type(args, {})
        == "replay"
    )


def test_manus_recording_reuses_live_engine_type():
    metadata = {"input_type": "manus_bihand_ros2"}

    assert (
        _bihand_replay_engine_input_type(
            _args(),
            metadata,
        )
        == "manus_bihand_ros2"
    )


def test_one_calibration_is_rejected():
    args = _args(right_manus_calibration=None)

    with pytest.raises(ValueError, match="requires both"):
        _bihand_replay_engine_input_type(
            args,
            {"input_type": "manus_bihand_ros2"},
        )


def test_non_manus_recording_is_rejected():
    with pytest.raises(
        ValueError,
        match="manus_bihand_ros2 recording",
    ):
        _bihand_replay_engine_input_type(
            _args(),
            {"input_type": "webcam"},
        )


def test_real_backend_is_rejected():
    with pytest.raises(ValueError, match="viewer-only"):
        _bihand_replay_engine_input_type(
            _args(backend="real"),
            {"input_type": "manus_bihand_ros2"},
        )
