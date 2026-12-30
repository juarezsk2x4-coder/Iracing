"""Decide which report the dashboard shows: a real one, or the bundled sample."""
from __future__ import annotations

import json
import pathlib

_ROOT = pathlib.Path(__file__).resolve().parent.parent
DEFAULT_REPORT = _ROOT / "report.json"
SAMPLE_REPORT = _ROOT / "data" / "sample_report.json"


def resolve_report(path: str | pathlib.Path | None = None) -> pathlib.Path:
    """Return `path` if given, else report.json, else the bundled sample.

    A path the user asked for must exist: silently showing sample data in its
    place would look like their own session.
    """
    if path is not None:
        p = pathlib.Path(path).expanduser()
        if not p.exists():
            raise FileNotFoundError(f"Data file not found: {p}")
        return p
    return DEFAULT_REPORT if DEFAULT_REPORT.exists() else SAMPLE_REPORT


def load_report(path: str | pathlib.Path | None = None) -> dict:
    return json.loads(resolve_report(path).read_text(encoding="utf-8"))
