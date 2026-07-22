"""Tests for calibrated MANUS latency parameter forwarding."""

from __future__ import annotations

import importlib
from types import SimpleNamespace

from somehand.app import BiHandRetargetingEngine
from somehand.cli import build_parser
from somehand.cli import runtime


def test_live_bihand_parser_accepts_latency_parameters():
    args = build_parser().parse_args(
        [
            "manus-bihand-ros2",
            "--left-topic",
            "/manus_glove_0",
            "--right-topic",
            "/manus_glove_1",
            "--left-manus-calibration",
            "left.json",
            "--right-manus-calibration",
            "right.json",
            "--manus-smooth-alpha",
            "0.35",
            "--manus-max-step-rad",
            "0.05",
        ]
    )

    assert args.manus_smooth_alpha == 0.35
    assert args.manus_max_step_rad == 0.05


def test_replay_parser_accepts_latency_parameters():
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
            "--manus-smooth-alpha",
            "0.35",
            "--manus-max-step-rad",
            "0.05",
        ]
    )

    assert args.manus_smooth_alpha == 0.35
    assert args.manus_max_step_rad == 0.05


def test_runtime_forwards_latency_parameters(monkeypatch):
    calls = []

    class FakeBiHandEngine:
        @classmethod
        def from_calibrated_manus_paths(cls, **kwargs):
            calls.append(kwargs)
            return object()

    monkeypatch.setattr(
        runtime,
        "BiHandRetargetingEngine",
        FakeBiHandEngine,
    )

    args = SimpleNamespace(
        config="bihand.yaml",
        backend="viewer",
        left_manus_calibration="left.json",
        right_manus_calibration="right.json",
        manus_smooth_alpha=0.35,
        manus_max_step_rad=0.05,
    )

    runtime.build_bihand_engine(
        args,
        input_type="manus_bihand_ros2",
    )

    assert calls[0]["smooth_alpha"] == 0.35
    assert calls[0]["max_step_rad"] == 0.05


def test_bihand_factory_forwards_to_both_sides(monkeypatch):
    module = importlib.import_module(
        BiHandRetargetingEngine.__module__
    )
    calls = []

    class FakeCalibratedEngine:
        @classmethod
        def from_config_path(cls, config_path, **kwargs):
            calls.append((config_path, kwargs))
            return object()

    monkeypatch.setattr(
        module,
        "CalibratedManusRetargetingEngine",
        FakeCalibratedEngine,
    )
    monkeypatch.setattr(
        module,
        "load_bihand_config",
        lambda path: SimpleNamespace(
            left_config_path="left.yaml",
            right_config_path="right.yaml",
        ),
    )

    class TestBiHandEngine(BiHandRetargetingEngine):
        def __init__(
            self,
            config,
            *,
            input_type,
            left_engine,
            right_engine,
        ):
            self.config = config
            self.input_type = input_type
            self.left_engine = left_engine
            self.right_engine = right_engine

    TestBiHandEngine.from_calibrated_manus_paths(
        config_path="bihand.yaml",
        left_calibration_path="left.json",
        right_calibration_path="right.json",
        smooth_alpha=0.35,
        max_step_rad=0.05,
    )

    assert len(calls) == 2

    for _config_path, kwargs in calls:
        assert kwargs["smooth_alpha"] == 0.35
        assert kwargs["max_step_rad"] == 0.05
