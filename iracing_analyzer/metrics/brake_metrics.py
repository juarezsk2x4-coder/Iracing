"""Brake-channel metrics: application rate, peak pressure consistency, trail-braking."""
from __future__ import annotations

from dataclasses import dataclass
from statistics import mean, pstdev

from ..corner_detector import Corner
from ..lap_splitter import LapData


BRAKE_THRESHOLD = 0.02
STEER_THRESHOLD_RAD = 0.05


@dataclass
class BrakeZone:
    corner_id: int
    onset_sample: int
    peak_sample: int
    release_sample: int
    peak_pressure: float
    application_rate_pct_per_100ms: float | None  # None if the start of the press was not seen
    trail_brake_duration_s: float | None
    trail_brake_inferred: bool  # True if SteeringWheelAngle missing


def extract_brake_zones(lap: LapData, corners: list[Corner]) -> list[BrakeZone]:
    """For each corner, find the brake zone preceding the apex."""
    brake = lap.data.get("Brake")
    if not brake:
        return []
    rate = lap.sample_rate_hz
    steering = lap.data.get("SteeringWheelAngle")
    zones: list[BrakeZone] = []
    lookback = int(rate * 3.0)  # 3-second look-back for the peak
    pressure = [float(v) if v is not None else 0.0 for v in brake]

    for idx, c in enumerate(corners):
        # stay between the neighbouring corners, whose braking is not this corner's
        floor = corners[idx - 1].apex_sample + 1 if idx > 0 else 0
        ceiling = min(len(pressure), c.apex_sample + int(rate * 0.5))
        if idx + 1 < len(corners):
            ceiling = min(ceiling, max(corners[idx + 1].entry_sample, c.apex_sample + 1))
        scan_start = max(floor, c.entry_sample - lookback)
        if ceiling <= scan_start:
            continue
        peak = max(range(scan_start, ceiling), key=lambda i: pressure[i])
        peak_val = pressure[peak]
        if peak_val <= BRAKE_THRESHOLD:
            continue

        # the zone is the unbroken press around the peak
        onset = peak
        while onset > floor and pressure[onset - 1] > BRAKE_THRESHOLD:
            onset -= 1
        release = peak
        while release + 1 < ceiling and pressure[release + 1] > BRAKE_THRESHOLD:
            release += 1

        rate_pct = _application_rate(pressure, floor, peak, rate)

        # trail-braking overlap
        trail_dur: float | None = None
        inferred = False
        if steering:
            overlap = 0
            for i in range(onset, release + 1):
                if i >= len(steering) or i >= len(brake):
                    break
                b = brake[i]
                s = steering[i]
                if b is None or s is None:
                    continue
                if float(b) > BRAKE_THRESHOLD and abs(float(s)) > STEER_THRESHOLD_RAD:
                    overlap += 1
            trail_dur = overlap / rate
        else:
            trail_dur = None
            inferred = True

        zones.append(
            BrakeZone(
                corner_id=c.corner_id,
                onset_sample=onset,
                peak_sample=peak,
                release_sample=release,
                peak_pressure=peak_val,
                application_rate_pct_per_100ms=rate_pct,
                trail_brake_duration_s=trail_dur,
                trail_brake_inferred=inferred,
            )
        )
    return zones


def _application_rate(pressure: list[float], floor: int, peak: int, rate: float) -> float | None:
    """Speed of the press from 10% to 90% of its peak, in % per 100 ms.

    Timing to the exact peak would score a fast stab followed by a slow squeeze as slow.
    None if the press began before `floor`, so its start was not seen.
    """
    low, high = 0.1 * pressure[peak], 0.9 * pressure[peak]
    start = next((i for i in range(peak - 1, floor - 1, -1) if pressure[i] <= low), None)
    if start is None:
        return None
    end = next(i for i in range(start + 1, peak + 1) if pressure[i] >= high)
    return (pressure[end] - pressure[start]) * 100.0 / ((end - start) / rate * 10.0)


def peak_pressure_cv(zones_by_lap: list[list[BrakeZone]]) -> dict[int, float]:
    """Compute coefficient of variation of peak pressure per corner across laps."""
    by_corner: dict[int, list[float]] = {}
    for laps_zones in zones_by_lap:
        for z in laps_zones:
            if z.corner_id < 0:
                continue  # unmatched corner, not comparable across laps
            by_corner.setdefault(z.corner_id, []).append(z.peak_pressure)
    out: dict[int, float] = {}
    for cid, vals in by_corner.items():
        if len(vals) < 2:
            continue
        m = mean(vals)
        if m <= 0:
            continue
        out[cid] = pstdev(vals) / m
    return out


def mean_application_rate(zones: list[BrakeZone]) -> float:
    rates = [z.application_rate_pct_per_100ms for z in zones if z.application_rate_pct_per_100ms is not None]
    return mean(rates) if rates else 0.0


def mean_trail_brake_pct(zones: list[BrakeZone], lap_duration_s: float) -> float | None:
    """Trail-braking time as a percentage of lap duration. None if not measurable."""
    measurable = [z for z in zones if z.trail_brake_duration_s is not None]
    if not measurable or lap_duration_s <= 0:
        return None
    total = sum(z.trail_brake_duration_s for z in measurable)
    return 100.0 * total / lap_duration_s
