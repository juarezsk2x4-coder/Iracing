"""Throttle smoothness and lift-count metrics."""
from __future__ import annotations

from ..corner_detector import Corner
from ..lap_splitter import LapData


EXIT_TAIL_S = 1.5  # keep watching this long after the corner's exit point
MIN_LIFT = 0.10  # 10% of pedal travel; smaller movement is foot and sensor noise


def _exit_windows(lap: LapData, corners: list[Corner], n: int) -> list[tuple[int, int]]:
    """Apex-to-exit sample ranges, cut at the next corner so no sample counts twice."""
    windows = []
    for idx, c in enumerate(corners):
        end = min(n, c.exit_sample + int(lap.sample_rate_hz * EXIT_TAIL_S))
        if idx + 1 < len(corners):
            end = min(end, corners[idx + 1].entry_sample)
        if end > c.apex_sample:
            windows.append((c.apex_sample, end))
    return windows


def _without_flicker(values: list) -> list:
    """Weighted 1-2-1 average, which cancels a signal that alternates every sample.

    Real pedals flicker a few percent between samples while held still, and a
    second difference would amplify that into apparent jerk.
    """
    out = [None if v is None else float(v) for v in values]
    src = list(out)
    for i in range(1, len(src) - 1):
        a, b, c = src[i - 1 : i + 2]
        if a is not None and b is not None and c is not None:
            out[i] = (a + 2 * b + c) / 4
    return out


def throttle_smoothness_score(lap: LapData, corners: list[Corner]) -> float:
    """Mean of |2nd-difference| of Throttle during corner-exit phases.

    Lower is smoother. Threshold of concern: > 0.015 per sample.
    """
    throttle = lap.data.get("Throttle")
    if not throttle or len(throttle) < 3 or not corners:
        return 0.0
    throttle = _without_flicker(throttle)
    total = 0.0
    count = 0
    for start, end in _exit_windows(lap, corners, len(throttle) - 1):
        for i in range(start + 1, end):
            t_prev = throttle[i - 1]
            t_cur = throttle[i]
            t_next = throttle[i + 1]
            if t_prev is None or t_cur is None or t_next is None:
                continue
            total += abs(float(t_next) - 2.0 * float(t_cur) + float(t_prev))
            count += 1
    if count == 0:
        return 0.0
    return total / count


def throttle_blip_count(lap: LapData, corners: list[Corner], min_lift: float = MIN_LIFT) -> int:
    """Count hesitations on corner exit: a lift of at least `min_lift`, then back on the throttle.

    A lift with no re-application is the driver slowing for the next corner, not hesitating.
    """
    throttle = lap.data.get("Throttle")
    if not throttle or not corners:
        return 0
    total = 0
    for start, end in _exit_windows(lap, corners, len(throttle)):
        lifted = False
        extreme: float | None = None  # peak so far, or lowest point so far once lifted
        for v in throttle[start:end]:
            if v is None:
                continue
            t = float(v)
            if extreme is None:
                extreme = t
            elif not lifted:
                extreme = max(extreme, t)
                if extreme - t >= min_lift:
                    lifted, extreme = True, t
            else:
                extreme = min(extreme, t)
                if t - extreme >= min_lift:
                    total += 1
                    lifted, extreme = False, t
    return total
