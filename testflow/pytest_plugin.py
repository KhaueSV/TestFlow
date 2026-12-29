"""Record one result per collected test item and capture browser evidence."""

import hashlib
import json
from pathlib import Path

import pytest
from selenium.common.exceptions import TimeoutException, WebDriverException

from .captures import capture_metadata, read_capture
from .timeline import collect_timeline

PRIORITY = {"passed": 0, "skipped": 1, "failed": 2, "error": 3}


def pytest_addoption(parser):
    group = parser.getgroup("testflow")
    group.addoption("--tf-output", type=Path, help="Diretório preparado pelo executor do TestFlow.")
    group.addoption("--tf-scenario", choices=("normal", "regressao"), default="normal")
    group.addoption("--tf-loredex-checkout", type=Path, help="Checkout local usado pela suíte LoreDex.")


def pytest_configure(config):
    output = config.getoption("--tf-output")
    if output is not None:
        config.pluginmanager.register(Evidence(output))


class Evidence:
    def __init__(self, output):
        self.output = output
        self.cases = {}
        self.images = output / "screenshots"
        self.images.mkdir(parents=True, exist_ok=True)

    @pytest.hookimpl(wrapper=True)
    def pytest_runtest_makereport(self, item, call):
        report = yield
        if report.nodeid not in self.cases:
            marker = item.get_closest_marker("caso")
            self.cases[report.nodeid] = {
                "node_id": report.nodeid,
                "name": marker.args[0] if marker else item.name,
                "status": "passed",
                "duration_ms": 0,
                "messages": [],
                "screenshot": None,
                "screenshot_kind": None,
                "evidence_note": None,
            }
        case = self.cases[report.nodeid]
        case["duration_ms"] += round(report.duration * 1000)
        state = report.outcome
        timed_out = call.excinfo is not None and isinstance(call.excinfo.value, TimeoutException)
        if report.failed and (report.when != "call" or timed_out):
            state = "error"
        if PRIORITY[state] > PRIORITY[case["status"]]:
            case["status"] = state
        if report.failed or report.skipped:
            exception_type = call.excinfo.type.__name__ if call.excinfo is not None else "Sem diagnóstico"
            case["messages"].append({
                "phase": report.when,
                "text": f"{exception_type} na linha {report.location[1] + 1} do caso de teste.",
            })
        checkpoint = report.when == "call" and report.passed and item.get_closest_marker("evidencia")
        if (report.failed or checkpoint) and not case["screenshot"]:
            driver = item.funcargs.get("driver")
            if driver is None or report.when == "teardown":
                case["evidence_note"] = "O navegador não estava disponível para captura nesta etapa."
            else:
                case["timeline"] = collect_timeline(driver)
                filename = hashlib.sha256(report.nodeid.encode("utf-8")).hexdigest()[:24] + ".png"
                try:
                    captured = driver.save_screenshot(str(self.images / filename))
                except (WebDriverException, OSError):
                    captured = False
                data = read_capture(self.images, filename) if captured else None
                if data:
                    case["screenshot"] = filename
                    case["screenshot_kind"] = "failure" if report.failed else "checkpoint"
                    case["evidence"] = capture_metadata(data, report.nodeid)
                    case["evidence_note"] = None
                else:
                    case["evidence_note"] = "O navegador não conseguiu salvar a captura."
        return report

    def pytest_sessionfinish(self, session):
        (self.output / "cases.json").write_text(
            json.dumps(list(self.cases.values()), ensure_ascii=False), encoding="utf-8",
        )
