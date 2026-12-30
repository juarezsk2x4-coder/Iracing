"""Regression tests for bugs found in review."""
from iracing_analyzer import cli
from iracing_analyzer.corner_detector import detect_corners
from iracing_analyzer.lap_splitter import LapData
from iracing_analyzer.metrics.brake_metrics import BrakeZone, peak_pressure_cv
from iracing_analyzer.metrics.steering_metrics import over_correction_count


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
