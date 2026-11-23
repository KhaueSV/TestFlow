"""Run the browser suite and publish a complete artifact directory."""

import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
from uuid import uuid4

from .records import CASE_LABELS, ROOT, RUN_LABELS
from .reports import render_report

SUITE_PATHS = {"cafe": "tests/browser", "loredex": "tests/loredex"}


def classify_run(exit_code, counts):
    if exit_code == 0:
        if counts["passed"] and not (counts["failed"] or counts["error"]):
            return "passed"
        if counts["skipped"] and counts["skipped"] == sum(counts.values()):
            return "skipped"
        return "error"
    if exit_code == 1 and counts["failed"] and not counts["error"]:
        return "failed"
    return "error"


def execute(root, scenario, *, suite="cafe", checkout=None, source=None):
    root.mkdir(parents=True, exist_ok=True)
    run_id = uuid4().hex
    started_at = datetime.now(timezone.utc).isoformat(timespec="milliseconds")
    started = monotonic()
    with TemporaryDirectory(dir=root, prefix=".in-progress-") as scratch:
        staging = Path(scratch) / run_id
        staging.mkdir()
        command = [
            sys.executable, "-m", "pytest", SUITE_PATHS[suite], "-q", "--tb=short",
            "-o", "junit_family=xunit2", f"--junitxml={staging / 'junit.xml'}",
            f"--tf-output={staging}", f"--tf-scenario={scenario}",
        ]
        if checkout:
            command.append(f"--tf-loredex-checkout={checkout}")
        message = None
        with (staging / "pytest.log").open("wb") as log:
            try:
                env = {**os.environ, "PYTHONUTF8": "1", "PYTHONUNBUFFERED": "1",
                       "PYTHONDONTWRITEBYTECODE": "1"}
                result = subprocess.run(command, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT,
                                        check=False)
                exit_code = result.returncode
            except KeyboardInterrupt:
                exit_code = 130
                message = "Execução interrompida pelo operador."
            except OSError as error:
                log.write(f"{error}\n".encode("utf-8", errors="replace"))
                exit_code = 3
                message = "O executor não conseguiu iniciar o Pytest."
        case_file = staging / "cases.json"
        cases = json.loads(case_file.read_text(encoding="utf-8")) if case_file.is_file() else []
        case_file.unlink(missing_ok=True)
        counts = {status: sum(case["status"] == status for case in cases) for status in CASE_LABELS}
        state = classify_run(exit_code, counts)
        if state == "error" and message is None:
            message = "A suíte teve um erro de execução. Consulte o log do Pytest para investigar."
        metadata = {
            "schema": 1, "id": run_id, "suite": suite, "source": source,
            "scenario": scenario, "started_at": started_at,
            "duration_ms": round((monotonic() - started) * 1000), "exit_code": exit_code,
            "status": state, "counts": counts, "cases": cases, "message": message,
        }
        (staging / "run.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n",
                                          encoding="utf-8")
        render_report(metadata, staging)
        destination = root / run_id
        staging.rename(destination)

    print(f"{RUN_LABELS[state]} · {counts['passed']}/{sum(counts.values())} passaram.")
    print(f"Relatórios e evidências em {destination}")
    return exit_code if exit_code != 0 or state != "error" else 3
