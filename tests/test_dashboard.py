"""The dashboard must open with and without a report."""
import copy
import json

import pytest

pytest.importorskip("flask")

import build_static
from iracing_analyzer import report_source
from webapp import app as webapp

BANNER = "Sample data: this is a made-up session"


@pytest.fixture
def sample():
    return json.loads(report_source.SAMPLE_REPORT.read_text(encoding="utf-8"))


@pytest.fixture
def no_report(monkeypatch, tmp_path):
    monkeypatch.setattr(report_source, "DEFAULT_REPORT", tmp_path / "missing.json")


def _render(tmp_path, report):
    data, out = tmp_path / "in.json", tmp_path / "out.html"
    data.write_text(json.dumps(report), encoding="utf-8")
    build_static.build(data, out)
    return out.read_text(encoding="utf-8")


def test_opens_with_labelled_sample_when_there_is_no_report(no_report):
    client = webapp.app.test_client()
    page = client.get("/")
    assert page.status_code == 200
    assert BANNER in page.text
    assert client.get("/api/data").json["meta"]["is_sample"] is True


def test_real_report_wins_and_has_no_sample_banner(monkeypatch, tmp_path, sample):
    del sample["meta"]["is_sample"]
    sample["meta"]["driver"] = "Real Driver"
    real = tmp_path / "report.json"
    real.write_text(json.dumps(sample), encoding="utf-8")
    monkeypatch.setattr(report_source, "DEFAULT_REPORT", real)
    page = webapp.app.test_client().get("/").text
    assert "Real Driver" in page
    assert BANNER not in page


def test_a_requested_report_that_is_missing_is_an_error(tmp_path):
    with pytest.raises(FileNotFoundError):
        report_source.resolve_report(tmp_path / "typo.json")


def test_static_page_escapes_report_text(tmp_path, sample):
    sample["meta"]["driver"] = "<img src=x onerror=alert(1)>"
    assert "<img src=x" not in _render(tmp_path, sample)


def test_page_renders_when_no_weakness_was_found(tmp_path, sample):
    sample["weaknesses"] = []
    assert "</html>" in _render(tmp_path, sample)


def test_hardware_verdict_follows_the_report(tmp_path, sample):
    upgrade = copy.deepcopy(sample)
    upgrade["hardware_verdict"] = "upgrade_recommended"
    assert "Hardware verdict: not the bottleneck" in _render(tmp_path, sample)
    assert "Hardware verdict: not the bottleneck" not in _render(tmp_path, upgrade)
