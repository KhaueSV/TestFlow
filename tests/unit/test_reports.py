import json

import pytest

from testflow.dashboard import create_app
from testflow.captures import capture_metadata
from testflow.records import list_runs
from testflow.reports import render_report
from testflow.runner import classify_run

RUN_ID = "a" * 32
SCREENSHOT = "b" * 24 + ".png"


def counts(passed=0, failed=0, error=0, skipped=0):
    return {"passed": passed, "failed": failed, "error": error, "skipped": skipped}


@pytest.mark.parametrize(("code", "result", "expected"), [
    (0, counts(passed=4, skipped=2), "passed"),
    (0, counts(skipped=6), "skipped"),
    (0, counts(), "error"),
    (1, counts(passed=5, failed=1), "failed"),
    (1, counts(passed=4, failed=1, error=1), "error"),
    (2, counts(passed=2), "error"),
])
def test_classifies_result(code, result, expected):
    assert classify_run(code, result) == expected


@pytest.fixture
def published(tmp_path):
    path = tmp_path / RUN_ID
    (path / "screenshots").mkdir(parents=True)
    (path / "screenshots" / SCREENSHOT).write_bytes(b"\x89PNG\r\n\x1a\n")
    run = {
        "schema": 1, "id": RUN_ID, "scenario": "regressao", "started_at": "2026-11-23T13:00:00+00:00",
        "duration_ms": 2000, "exit_code": 1, "status": "failed", "counts": counts(failed=1),
        "message": None, "cases": [{
            "node_id": "tests::test_checkout", "name": "Manter o total", "status": "failed",
            "duration_ms": 1500, "messages": [{"phase": "call", "text": "<script>diagnóstico</script>"}],
            "screenshot": SCREENSHOT, "evidence_note": None,
        }],
    }
    (path / "run.json").write_text(json.dumps(run), encoding="utf-8")
    render_report(run, path)
    return tmp_path


def test_history_ignores_incomplete_and_invalid_directories(published):
    partial = published / ".in-progress-temp"
    partial.mkdir()
    (partial / "run.json").write_text("{}", encoding="utf-8")
    invalid = published / ("c" * 32)
    invalid.mkdir()
    (invalid / "run.json").write_text("{", encoding="utf-8")
    assert [run["id"] for run in list_runs(published)] == [RUN_ID]


def test_dashboard_filters_and_downloads_report(published):
    app = create_app(published)
    with app.test_client() as browser:
        assert browser.get("/health").json == {"status": "ok"}
        assert "Regressão simulada" in browser.get("/?status=failed").get_data(as_text=True)
        assert "Nenhuma execução com este estado" in browser.get("/?status=passed").get_data(as_text=True)
        detail = browser.get(f"/runs/{RUN_ID}")
        assert detail.status_code == 200
        assert "10:00" in detail.get_data(as_text=True)
        assert "&lt;script&gt;" in detail.get_data(as_text=True)
        report = browser.get(f"/runs/{RUN_ID}/files/report.html")
        assert "attachment" in report.headers["Content-Disposition"]
        assert "data:image/png;base64," in report.get_data(as_text=True)
        assert "<script>" not in report.get_data(as_text=True)
        assert browser.get(f"/runs/{RUN_ID}/screenshots/{SCREENSHOT}").mimetype == "image/png"
        assert browser.get(f"/runs/{RUN_ID}/files/cases.json").status_code == 404
        assert browser.get(f"/runs/{RUN_ID}/screenshots/other.png").status_code == 404
        assert browser.get("/runs/invalid").status_code == 404


def test_suite_filter_reads_old_runs_and_exposes_git_revision(published):
    original = json.loads((published / RUN_ID / "run.json").read_text(encoding="utf-8"))
    source = {"revision": "c" * 40, "tracked_changes": False}
    new_id = "d" * 32
    current = {**original, "id": new_id, "suite": "loredex", "source": source}
    folder = published / new_id
    folder.mkdir()
    (folder / "run.json").write_text(json.dumps(current), encoding="utf-8")
    with create_app(published).test_client() as browser:
        assert "Regressão simulada" in browser.get("/?suite=cafe").text
        page = browser.get("/?suite=loredex&status=failed").text
        assert "Simulado LoreDex" in page
        assert "Regressão simulada" not in page
        assert source["revision"] in browser.get(f"/runs/{new_id}").text


def test_download_rejects_capture_modified_after_publication(published):
    root = published / RUN_ID
    screenshot = root / "screenshots" / SCREENSHOT
    run_file = root / "run.json"
    run = json.loads(run_file.read_text(encoding="utf-8"))
    case = run["cases"][0]
    case["evidence"] = capture_metadata(screenshot.read_bytes(), case["node_id"])
    run_file.write_text(json.dumps(run), encoding="utf-8")
    with create_app(published).test_client() as browser:
        url = f"/runs/{RUN_ID}/screenshots/{SCREENSHOT}"
        assert browser.get(url).headers["X-Evidence-SHA256"] == case["evidence"]["sha256"]
        screenshot.write_bytes(screenshot.read_bytes() + b"edited")
        assert browser.get(url).status_code == 404
