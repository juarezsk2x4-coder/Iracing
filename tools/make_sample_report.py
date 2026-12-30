"""Regenerate data/sample_report.json from a made-up session.

The session is synthetic and runs through the real analysis pipeline, so the
sample always matches the shape of a real report and holds nobody's data.
"""
import json
import math
import pathlib
import random
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from iracing_analyzer.hardware_db import recommend_hardware  # noqa: E402
from iracing_analyzer.ibt_parser import ParsedSession  # noqa: E402
from iracing_analyzer.json_export import export_json  # noqa: E402
from iracing_analyzer.metrics.registry import compute_metrics  # noqa: E402
from iracing_analyzer.ranking import rank_weaknesses  # noqa: E402
from iracing_analyzer.recommendations.ingame_config import generate_settings  # noqa: E402
from iracing_analyzer.recommendations.practice_plan import generate_drills  # noqa: E402
from iracing_analyzer.report import DriverContext  # noqa: E402
from iracing_analyzer.root_cause import HardwareInfo, classify_weaknesses  # noqa: E402

RATE = 60.0
LAPS = 6
# (samples from corner start to end, apex speed in m/s, peak brake)
CORNERS = [(780, 32, .85), (660, 45, .60), (840, 24, .95), (600, 50, .45),
           (720, 38, .70), (780, 28, .90), (660, 42, .65)]
TOP_SPEED = 68.0


def build_session() -> ParsedSession:
    rng = random.Random(7)
    ch = {k: [] for k in ("Speed", "Brake", "Throttle", "SteeringWheelAngle",
                          "LapDist", "Lap", "OnPitRoad")}
    for lap in range(1, LAPS + 1):
        dist = 0.0
        for n, apex_speed, peak in CORNERS:
            apex = apex_speed - (0 if lap == 4 else rng.uniform(.3, 2.5))
            pressure = peak * rng.uniform(.85, 1.05)
            n += 0 if lap == 4 else rng.randint(2, 14)  # lap 4 is the quickest
            lift_at = rng.uniform(.66, .8)
            for i in range(n):
                w = i / n
                dip = (1 - math.cos(2 * math.pi * w)) / 2
                speed = TOP_SPEED - (TOP_SPEED - apex) * dip ** 8
                brake = 0.0
                if .2 <= w < .3:
                    brake = pressure * (w - .2) / .1
                elif .3 <= w < .47:
                    brake = pressure * (.47 - w) / .17
                throttle = 1.0 if w < .18 else 0.0
                if w > .55:
                    throttle = min(1.0, (w - .55) / .25)
                    if abs(w - lift_at) < .012:
                        throttle *= .6
                steer = .6 * math.sin(math.pi * (w - .32) / .4) if .32 < w < .72 else 0.0
                if steer:
                    steer += rng.gauss(0, .02)
                dist += speed / RATE
                for key, value in (("Speed", speed), ("Brake", min(brake, 1.0)),
                                   ("Throttle", throttle), ("SteeringWheelAngle", steer),
                                   ("LapDist", dist), ("Lap", lap), ("OnPitRoad", False)):
                    ch[key].append(value)
    return ParsedSession(
        channels_available=sorted(ch), missing_channels=[], channel_meta={},
        session_info={}, weekend_info={}, data=ch, sample_rate_hz=RATE,
        total_samples=len(ch["Lap"]), source_path="sample (synthetic)",
    )


def main() -> None:
    metrics = compute_metrics(build_session())
    hardware = HardwareInfo(wheel_model="Sample wheelbase", wheel_torque_nm=12.0,
                            pedals_model="Sample pedals", pedals_type="load_cell", has_rig=True)
    driver = DriverContext(name="Sample driver", irating=1500, target="see the dashboard",
                           car="Sample GT3 car", track="Sample circuit", brand_constraint="any")
    weaknesses = rank_weaknesses(metrics)
    classify_weaknesses(weaknesses, hardware)
    out = ROOT / "data" / "sample_report.json"
    export_json(metrics, weaknesses, hardware,
                recommend_hardware(weaknesses, hardware, 0.0, "any"),
                generate_settings(weaknesses, hardware, driver.car),
                generate_drills(weaknesses, max_drills=3), driver, out)

    report = json.loads(out.read_text(encoding="utf-8"))
    report["meta"]["is_sample"] = True
    for lap in report["telemetry"].values():
        for name, values in lap.items():
            lap[name] = [round(v, 3) for v in values]
    out.write_text(json.dumps(report, ensure_ascii=False, separators=(",", ":")) + "\n",
                   encoding="utf-8")
    print(f"Wrote {out} ({out.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
