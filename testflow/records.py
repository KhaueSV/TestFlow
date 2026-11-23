"""Load completed runs and share their display labels."""

import json
import os
import re
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
RUN_ID = re.compile(r"[0-9a-f]{32}")
SCREENSHOT = re.compile(r"[0-9a-f]{24}\.png")
CASE_LABELS = {"passed": "Passou", "failed": "Falhou", "error": "Erro", "skipped": "Ignorado"}
RUN_LABELS = {"passed": "Aprovada", "failed": "Com falhas", "error": "Com erro", "skipped": "Ignorada"}
SCENARIOS = {"normal": "Normal", "regressao": "Regressão simulada"}
SUITES = {"cafe": "Estação Café", "loredex": "LoreDex"}
PHASES = {"setup": "Preparação", "call": "Execução", "teardown": "Encerramento"}


def artifacts_root():
    return Path(os.environ.get("TESTFLOW_ARTIFACTS", ROOT / "artifacts")).resolve()


def display_time(value):
    zone = ZoneInfo(os.environ.get("TESTFLOW_TIMEZONE", "America/Sao_Paulo"))
    return datetime.fromisoformat(value).astimezone(zone).strftime("%d/%m/%Y às %H:%M")


def display_duration(milliseconds):
    return f"{milliseconds / 1000:.2f}".replace(".", ",") + " s"


def run_name(run):
    if run.get("suite") == "loredex":
        return "Simulado LoreDex"
    return SCENARIOS[run["scenario"]]


def read_run(root, run_id):
    if not RUN_ID.fullmatch(run_id):
        return None
    try:
        data = json.loads((root / run_id / "run.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or data.get("schema") != 1 or data.get("id") != run_id:
        return None
    if data.get("status") not in RUN_LABELS or data.get("scenario") not in SCENARIOS:
        return None
    if not {"started_at", "duration_ms", "exit_code", "counts", "cases", "message"} <= data.keys():
        return None
    data.setdefault("suite", "cafe")
    if data["suite"] not in SUITES:
        return None
    data.setdefault("source", None)
    return data


def list_runs(root):
    if not root.exists():
        return []
    records = [run for path in root.iterdir() if (run := read_run(root, path.name)) is not None]
    return sorted(records, key=lambda entry: (entry["started_at"], entry["id"]), reverse=True)
