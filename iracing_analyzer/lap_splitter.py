"""Split a ParsedSession into per-lap data slices and find the reference lap."""
from __future__ import annotations

from dataclasses import dataclass

from .ibt_parser import ParsedSession


MIN_VALID_LAP_SECONDS = 30.0
PIT_SPEED_MPS = 8.0
MAX_DIST_STEP_M = 50.0  # no car covers this in one sample; a reset does
MIN_LAP_COVERAGE = 0.95  # share of the track a lap must cover to count


@dataclass
class LapData:
    lap_number: int
    start_sample: int
    end_sample: int
    lap_time_s: float | None
    is_valid: bool
    data: dict[str, list]
    sample_rate_hz: float

    @property
    def duration_s(self) -> float:
        return (self.end_sample - self.start_sample) / self.sample_rate_hz


def _slice_data(session: ParsedSession, start: int, end: int) -> dict[str, list]:
    out: dict[str, list] = {}
    for ch, arr in session.data.items():
        if arr is None:
            out[ch] = None
            continue
        out[ch] = arr[start:end]
    return out


def _lap_appears_pit(lap_data: dict[str, list]) -> bool:
    pit = lap_data.get("OnPitRoad")
    if pit:
        return any(bool(v) for v in pit)
    speed = lap_data.get("Speed") or []
    if not speed:
        return False
    # heuristic: if more than 40% of samples below pit speed, treat as pit lap
    below = sum(1 for v in speed if v is not None and v < PIT_SPEED_MPS)
    return below > 0.4 * len(speed)


def _track_length_m(session: ParsedSession) -> float:
    """Length from the file's own track info ("6.9293 km"), else the furthest point reached."""
    parts = str(session.weekend_info.get("TrackLength") or "").split()
    if len(parts) == 2 and parts[1] == "km":
        try:
            return float(parts[0]) * 1000
        except ValueError:
            pass
    return max((d for d in session.data.get("LapDist") or [] if d is not None), default=0.0)


def _covers_full_lap(lap_data: dict[str, list], track_length_m: float, rate: float) -> bool:
    """False for laps cut short: a grid start part-way round, a reset, or a recording that ends."""
    if track_length_m <= 0:
        return True  # track length unknown, nothing to compare with
    travelled = sum(v for v in lap_data["Speed"] if v is not None) / rate
    return travelled >= MIN_LAP_COVERAGE * track_length_m


def _has_reset(lap_data: dict[str, list], track_length_m: float) -> bool:
    """True if the car was put back elsewhere on track, so part of the lap was driven twice."""
    dist = [d for d in lap_data.get("LapDist") or [] if d is not None]
    for prev, cur in zip(dist, dist[1:]):
        step = abs(cur - prev)
        # LapDist may wrap at the line a sample after Lap changes; that is not a reset
        if step > MAX_DIST_STEP_M and not (track_length_m > 0 and step > 0.95 * track_length_m):
            return True
    return False


def split_laps(session: ParsedSession) -> list[LapData]:
    """Detect lap boundaries via the `Lap` channel and slice each lap."""
    lap_ch = session.data.get("Lap")
    if not lap_ch:
        raise ValueError("Lap channel missing — cannot split laps")

    boundaries: list[int] = [0]
    prev = lap_ch[0]
    for i in range(1, len(lap_ch)):
        cur = lap_ch[i]
        if cur != prev:
            boundaries.append(i)
            prev = cur
    boundaries.append(len(lap_ch))

    laps: list[LapData] = []
    lap_last = session.data.get("LapLastLapTime")
    rate = session.sample_rate_hz
    track_length_m = _track_length_m(session)

    for idx in range(len(boundaries) - 1):
        start = boundaries[idx]
        end = boundaries[idx + 1]
        if end - start < 2:
            continue
        lap_number = int(lap_ch[start]) if lap_ch[start] is not None else idx
        sliced = _slice_data(session, start, end)
        duration_s = (end - start) / rate

        lap_time: float | None = None
        if lap_last:
            # iRacing updates LapLastLapTime up to ~2 s into the next lap; until
            # then it still holds the time of the lap before this one
            if end < len(lap_last):
                stale = lap_last[end - 1]
                updated = next((t for t in lap_last[end : end + int(5 * rate)] if t != stale), None)
                if updated and updated > 0:
                    lap_time = float(updated)
        if lap_time is None and duration_s >= MIN_VALID_LAP_SECONDS:
            lap_time = duration_s

        is_pit = _lap_appears_pit(sliced)
        is_valid = (
            not is_pit
            and _covers_full_lap(sliced, track_length_m, rate)
            and not _has_reset(sliced, track_length_m)
            and duration_s >= MIN_VALID_LAP_SECONDS
            and lap_time is not None
            and lap_time >= MIN_VALID_LAP_SECONDS
        )

        laps.append(
            LapData(
                lap_number=lap_number,
                start_sample=start,
                end_sample=end,
                lap_time_s=lap_time,
                is_valid=is_valid,
                data=sliced,
                sample_rate_hz=rate,
            )
        )
    return laps


def find_reference_lap(laps: list[LapData]) -> LapData | None:
    """Return the valid lap with the lowest lap_time_s."""
    valid = [l for l in laps if l.is_valid and l.lap_time_s is not None]
    if not valid:
        return None
    return min(valid, key=lambda l: l.lap_time_s)
