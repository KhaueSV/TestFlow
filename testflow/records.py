"""Load completed runs and share their display labels."""

import json
import os
import re
from collections import Counter
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from jsonschema import Draft202012Validator, ValidationError

ROOT = Path(__file__).resolve().parent.parent
RUN_ID = re.compile(r"[0-9a-f]{32}")
SCREENSHOT = re.compile(r"[0-9a-f]{24}\.png")
CASE_LABELS = {"passed": "Passou", "failed": "Falhou", "error": "Erro", "skipped": "Ignorado"}
RUN_LABELS = {"passed": "Aprovada", "failed": "Com falhas", "error": "Com erro", "skipped": "Ignorada"}
SCENARIOS = {"normal": "Normal", "regressao": "Regressão simulada"}
SUITES = {"cafe": "Estação Café", "loredex": "LoreDex"}
PHASES = {"setup": "Preparação", "call": "Execução", "teardown": "Encerramento"}
RUN_SCHEMA = json.loads(Path(__file__).with_name("run-schema.json").read_text(encoding="utf-8"))
Draft202012Validator.check_schema(RUN_SCHEMA)
RUN_VALIDATOR = Draft202012Validator(RUN_SCHEMA, format_checker=Draft202012Validator.FORMAT_CHECKER)


def validate_run(data):
    RUN_VALIDATOR.validate(data)
    # Parse explicitly even when the optional JSON Schema date-time checker is absent.
    if datetime.fromisoformat(data["started_at"]).utcoffset() is None:
        raise ValueError("A execução precisa registrar o fuso horário do início.")
    cases = Counter(case["status"] for case in data["cases"])
    if any(cases[status] != count for status, count in data["counts"].items()):
        raise ValueError("As contagens não correspondem aos casos da execução.")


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
        validate_run(data)
    except (OSError, ValueError, ValidationError):
        return None
    if data["id"] != run_id:
        return None
    data.setdefault("suite", "cafe")
    data.setdefault("source", None)
    return data


def list_runs(root):
    if not root.exists():
        return []
    records = [run for path in root.iterdir() if (run := read_run(root, path.name)) is not None]
    return sorted(records, key=lambda entry: (entry["started_at"], entry["id"]), reverse=True)
