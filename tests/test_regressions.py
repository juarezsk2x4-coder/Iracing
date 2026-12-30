"""Regression tests for bugs found in review."""
import json

from iracing_analyzer import cli
from iracing_analyzer.corner_detector import detect_corners
from iracing_analyzer.ibt_parser import OPTIONAL_CHANNELS, ParsedSession
from iracing_analyzer.json_export import export_json
from iracing_analyzer.lap_splitter import LapData, find_reference_lap, split_laps
from iracing_analyzer.metrics.brake_metrics import BrakeZone, peak_pressure_cv
from iracing_analyzer.metrics.registry import compute_metrics
from iracing_analyzer.metrics.steering_metrics import over_correction_count
from iracing_analyzer.report import DriverContext
from iracing_analyzer.root_cause import HardwareInfo


def _lap(speed, **channels):
    return LapData(1, 0, len(speed), len(speed) / 60, True, {"Speed": speed, **channels}, 60.0)


def _interpolate(points):
    out = []
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        out += [y0 + (y1 - y0) * i / (x1 - x0) for i in range(x1 - x0)]
    return out + [points[-1][1]]


def test_overlapping_corners_keep_the_deepest_apex():
    # a dip to 40, a small rise, then a dip to 38: one corner, apex at the second
    points = [(0, 60), (40, 60), (60, 40), (78, 42.5), (96, 38), (130, 60), (200, 60)]
    (corner,) = detect_corners(_lap(_interpolate(points)))
    assert abs(corner.apex_sample - 96) <= 2


def test_unmatched_corners_are_left_out_of_brake_consistency():
    def zone(cid, peak):
        fields = {f: 0 for f in BrakeZone.__dataclass_fields__}
        return BrakeZone(**{**fields, "corner_id": cid, "peak_pressure": peak})
    cv = peak_pressure_cv([[zone(1, .8), zone(-1, .2)], [zone(1, .8), zone(-1, .9)]])
    assert set(cv) == {1}


def test_over_correction_skips_missing_middle_sample():
    speed = _interpolate([(0, 60), (40, 60), (80, 30), (120, 60), (160, 60)])
    lap = _lap(speed)
    corners = detect_corners(lap)
    assert corners
    steering = [0.5] * len(speed)
    steering[80] = None
    steering[81] = 0.6
    lap.data["SteeringWheelAngle"] = steering
    assert over_correction_count(lap, corners) == 0


def test_explicit_zero_flags_are_not_replaced_by_prompt_defaults(monkeypatch):
    monkeypatch.setattr("builtins.input", lambda _: "")
    args = cli.build_parser().parse_args(
        ["--ibt", "x.ibt", "--wheel-torque", "0", "--irating", "0"])
    hardware, driver, _ = cli.conversational_prompt(args)
    assert hardware.wheel_torque_nm == 0
    assert driver.irating == 0


def test_acceleration_channels_use_iracing_names():
    assert {"LatAccel", "LongAccel"} <= set(OPTIONAL_CHANNELS)


def test_slowing_down_in_a_straight_line_is_not_a_corner():
    speed = _interpolate([(0, 60), (40, 60), (80, 30), (120, 60), (160, 60)])
    assert detect_corners(_lap(speed, LatAccel=[0.2] * len(speed))) == []
    assert len(detect_corners(_lap(speed, LatAccel=[-15.0] * len(speed)))) == 1


def test_corner_with_long_braking_and_slow_exit_is_found():
    # 1.7 s from top speed to apex, flattening out before the slowest point
    speed = _interpolate([(0, 60), (60, 60), (110, 32), (160, 30), (230, 32), (300, 60), (360, 60)])
    assert len(detect_corners(_lap(speed))) == 1


def test_repeated_lap_number_keeps_both_traces(tmp_path):
    one = _interpolate([(0, 60), (900, 60), (960, 30), (1020, 60), (1999, 60)])
    n = len(one)
    data = {"Speed": one * 3, "Brake": [0.0] * 3 * n, "Throttle": [1.0] * 3 * n,
            "Lap": [8] * n + [9] * n + [8] * n}
    metrics = compute_metrics(ParsedSession([], [], {}, {}, {}, 3 * n, 60.0, data))
    out = tmp_path / "r.json"
    export_json(metrics, [], HardwareInfo(), [], [], [], DriverContext(), out)
    report = json.loads(out.read_text())
    assert [lap["lap_key"] for lap in report["laps"]] == ["8", "9", "8.2"]
    assert set(report["telemetry"]) == {"8", "9", "8.2"}


def test_partial_lap_is_never_the_reference():
    # a 40 s half lap from the grid, then a full 80 s lap of a 4 km track
    data = {"Speed": [50.0] * 7200, "Lap": [0] * 2400 + [1] * 4800,
            "LapDist": [2000 + 50 * i / 60 for i in range(2400)] + [50 * i / 60 for i in range(4800)]}
    laps = split_laps(ParsedSession([], [], {}, {}, {}, 7200, 60.0, data))
    assert [lap.is_valid for lap in laps] == [False, True]
    assert find_reference_lap(laps).lap_number == 1


def test_recording_with_only_part_of_a_lap_has_no_valid_lap():
    # 40 s driven on a 6.9 km track: LapDist alone cannot show the lap is short
    data = {"Speed": [50.0] * 2400, "Lap": [0] * 2400, "LapDist": [50 * i / 60 for i in range(2400)]}
    session = ParsedSession([], [], {}, {}, {"TrackLength": "6.9293 km"}, 2400, 60.0, data)
    assert [lap.is_valid for lap in split_laps(session)] == [False]


def test_lap_time_belongs_to_the_lap_that_set_it():
    # LapLastLapTime changes a little after the line, as in real recordings
    n = 60 * 90
    last = [0.0] * n + [0.0] * 60 + [90.004] * (n - 60) + [90.004] * 60 + [89.5] * (n - 60)
    data = {"Speed": [50.0] * 3 * n, "Lap": [1] * n + [2] * n + [3] * n, "LapLastLapTime": last}
    laps = split_laps(ParsedSession([], [], {}, {}, {}, 3 * n, 60.0, data))
    assert [lap.lap_time_s for lap in laps] == [90.004, 89.5, 90.0]
