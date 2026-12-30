"""Bugs found by checking the report against a real 60 Hz recording."""
import json
import pathlib
import random
import subprocess
import sys

from iracing_analyzer import cli
from iracing_analyzer.corner_detector import Corner
from iracing_analyzer.hardware_db import recommend_hardware
from iracing_analyzer.ibt_parser import ParsedSession
from iracing_analyzer.json_export import export_json
from iracing_analyzer.lap_splitter import LapData, split_laps
from iracing_analyzer.metrics.brake_metrics import extract_brake_zones, mean_application_rate
from iracing_analyzer.metrics.registry import LapMetrics, MetricsResult
from iracing_analyzer.metrics.throttle_metrics import throttle_blip_count, throttle_smoothness_score
from iracing_analyzer.ranking import RootCause, Weakness, rank_weaknesses
from iracing_analyzer.recommendations.ingame_config import generate_settings
from iracing_analyzer.report import DriverContext, render_report
from iracing_analyzer.root_cause import HardwareInfo

ROOT = pathlib.Path(__file__).resolve().parent.parent
HYDRAULIC = HardwareInfo("Wheel", 18.0, "Pedals", "hydraulic", True)


def _lap(n=600, **data):
    return LapData(1, 0, n, n / 60, True, data, 60.0)


def _corner(cid, entry, apex, exit_s, dist=None):
    return Corner(cid, entry, apex, exit_s, dist, dist, dist, 30.0, 40.0, "braking")


def _weakness(key="brake_cv", cause=RootCause.TECHNIQUE):
    return Weakness(key=key, name=key, metric_value=0.3, metric_unit="", lap_time_cost_s=0.3,
                    cost_math="", channels_used=[], inference_flag=None, root_cause=cause)


def _result(corner_counts, ref_index=0):
    lms = []
    for count in corner_counts:
        corners = [_corner(i + 1, i * 60, i * 60 + 20, i * 60 + 40, 100.0 * (i + 1)) for i in range(count)]
        lms.append(LapMetrics(_lap(Speed=[40.0] * 600), corners, [], 0.0, None, 0.0, 0, None, 0, [], 0.0))
    session = ParsedSession([], [], {}, {}, {}, 600, 60.0, {}, "/home/someone/private/a.ibt")
    return MetricsResult(session, [m.lap for m in lms], lms[ref_index].lap, lms, {1: 0.27}, {})


# --- laps ---

def test_lap_with_a_reset_back_down_the_track_is_not_valid():
    # 25 s driven, reset to 129 m, then the whole 4 km again: long enough to look complete
    first = [50 * i / 60 for i in range(1500)]
    data = {"Speed": [50.0] * 6300, "Lap": [1] * 6300,
            "LapDist": first + [129 + 50 * i / 60 for i in range(4800)]}
    session = ParsedSession([], [], {}, {}, {"TrackLength": "4.0 km"}, 6300, 60.0, data)
    assert [lap.is_valid for lap in split_laps(session)] == [False]


def test_finish_line_wrap_one_sample_late_is_not_a_reset():
    dist = [3999.0] + [50 * i / 60 for i in range(4799)]
    data = {"Speed": [50.0] * 4800, "Lap": [1] * 4800, "LapDist": dist}
    session = ParsedSession([], [], {}, {}, {"TrackLength": "4.0 km"}, 4800, 60.0, data)
    assert [lap.is_valid for lap in split_laps(session)] == [True]


# --- throttle ---

def test_pedal_noise_is_not_a_lift():
    rng = random.Random(1)
    throttle = [min(1.0, max(0.0, (i - 100) / 60)) - rng.uniform(0, .02) for i in range(600)]
    assert throttle_blip_count(_lap(Throttle=throttle), [_corner(1, 60, 100, 140)]) == 0


def test_a_lift_and_reapply_counts_once_even_when_corner_exits_overlap():
    throttle = [1.0] * 600
    throttle[150:160] = [0.5] * 10
    corners = [_corner(1, 60, 100, 140), _corner(2, 170, 200, 240)]
    assert throttle_blip_count(_lap(Throttle=throttle), corners) == 1


def test_lifting_to_brake_for_the_next_corner_is_not_hesitation():
    throttle = [1.0] * 170 + [0.0] * 430
    assert throttle_blip_count(_lap(Throttle=throttle), [_corner(1, 60, 100, 140)]) == 0


# --- brakes ---

def test_fast_brake_is_not_scored_as_slow_when_braking_started_before_the_window():
    # brake from 0 to 90% in 6 samples (100 ms), then held for 4 s up to the corner
    brake = [0.0] * 100 + [.15, .30, .45, .60, .75, .90] + [.90] * 260 + [0.0] * 234
    zones = extract_brake_zones(_lap(Brake=brake), [_corner(1, 340, 360, 380)])
    assert mean_application_rate(zones) > 60


def test_brake_zone_does_not_reach_back_into_the_previous_corner():
    brake = [0.0] * 600
    brake[80:100] = [.9] * 20
    brake[200:206] = [.1, .2, .3, .4, .5, .5]
    zones = extract_brake_zones(_lap(Brake=brake), [_corner(1, 90, 110, 130), _corner(2, 205, 215, 230)])
    assert [round(z.peak_pressure, 1) for z in zones] == [0.9, 0.5]
    assert zones[1].onset_sample == 200


# --- ranking and reports ---

def test_costs_use_the_reference_laps_corner_count():
    brake = next(w for w in rank_weaknesses(_result([6, 12])) if w.key == "brake_cv")
    assert "× 6 corners" in brake.cost_math


def test_hardware_limited_without_budget_is_not_reported_as_fine(tmp_path):
    hw = HardwareInfo("Belt wheel", 2.0, "Basic pedals", "potentiometer", False)
    ws, res, drv = [_weakness(cause=RootCause.HARDWARE)], _result([6]), DriverContext()
    recs = recommend_hardware(ws, hw, 0.0)
    report = render_report(res, ws, hw, recs, [], [], drv)
    assert "not the bottleneck" not in report
    assert "2.0 Nm DD" not in report
    export_json(res, ws, hw, recs, [], [], drv, tmp_path / "r.json")
    assert json.loads((tmp_path / "r.json").read_text("utf-8"))["hardware_verdict"] == "hardware_limited"


def test_corners_carry_a_track_position_and_no_official_turn_number(tmp_path):
    ws, res = [_weakness()], _result([6])
    ws[0].corner_ids = [1]
    report = render_report(res, ws, HYDRAULIC, [], [], [], DriverContext())
    assert "corner 1 (100 m)" in report
    export_json(res, ws, HYDRAULIC, [], [], [], DriverContext(), tmp_path / "r.json")
    out = json.loads((tmp_path / "r.json").read_text("utf-8"))
    assert out["corners"][0]["lap_dist_m"] == 100.0


def test_exports_do_not_reveal_the_local_folder(tmp_path):
    res = _result([6])
    assert "/home/someone" not in render_report(res, [], HYDRAULIC, [], [], [], DriverContext())
    export_json(res, [], HYDRAULIC, [], [], [], DriverContext(), tmp_path / "r.json")
    assert "/home/someone" not in (tmp_path / "r.json").read_text("utf-8")


def test_files_are_written_as_utf8_on_windows_too():
    # iRacing PCs run Windows, where the default encoding cannot hold the report's symbols
    code = ("import pathlib,sys,tempfile;sys.path.insert(0,'tests');sys.path.insert(0,'.');"
            "import test_real_recording_bugs as t;t._write_everything(pathlib.Path(tempfile.mkdtemp()))")
    run = subprocess.run([sys.executable, "-X", "warn_default_encoding", "-c", code],
                         cwd=ROOT, capture_output=True, text=True)
    assert run.returncode == 0, run.stderr
    ours = [l for l in run.stderr.splitlines() if "EncodingWarning" in l and "iracing_analyzer" in l]
    assert ours == []


def _write_everything(folder):
    res, ws = _result([6]), [_weakness()]
    cli.run_analysis = lambda *a: ("✓", res, ws, recommend_hardware(ws, HYDRAULIC, 0.0), [], [])
    assert cli.main(["--ibt", "x", "--non-interactive", "--output", str(folder / "r.md")]) == 0


# --- settings advice ---

def test_hydraulic_pedals_get_the_linear_brake_force_factor():
    recs = generate_settings([_weakness()], HYDRAULIC)
    factor = next(r for r in recs if r.setting_name == "Brake Force Factor")
    assert factor.recommended_value.startswith("0 ")


def test_no_advice_about_settings_that_could_not_be_found_in_iracing():
    text = str(generate_settings([_weakness(), _weakness("mid_corner_speed")], HYDRAULIC))
    assert "braketable" not in text and "Look Ahead" not in text


def test_pedal_type_flag_is_used_in_interactive_mode(monkeypatch):
    monkeypatch.setattr("builtins.input", lambda *_: "")
    args = cli.build_parser().parse_args(["--ibt", "x", "--pedal-type", "potentiometer"])
    assert cli.conversational_prompt(args)[0].pedals_type == "potentiometer"


def test_flicker_at_full_throttle_is_not_coarse_throttle():
    # real pedal signal while held flat: 0.96, 1.0, 0.95, 1.0 ... one sample apart
    flicker = [1.0 if i % 2 else 0.96 for i in range(600)]
    assert throttle_smoothness_score(_lap(Throttle=flicker), [_corner(1, 60, 100, 140)]) < 0.015


def test_stabbing_the_throttle_is_still_coarse():
    stabs = [0.2 if (i // 6) % 2 else 1.0 for i in range(600)]
    assert throttle_smoothness_score(_lap(Throttle=stabs), [_corner(1, 60, 100, 140)]) > 0.015


def test_min_force_advice_depends_on_the_wheel_type():
    def min_force(hw):
        return next(r for r in generate_settings([], hw) if r.setting_name == "Min Force").recommended_value
    assert min_force(HYDRAULIC) == "0%"
    assert min_force(HardwareInfo("Belt wheel", 2.0, "Pedals", "potentiometer")) != "0%"
