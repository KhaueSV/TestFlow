import os
import shutil
from http.client import HTTPConnection
from threading import Barrier
from urllib.parse import urlsplit

import pytest

from testflow.loredex import _browser_server, _copy_checkout, local_loredex
from testflow.records import validate_run
from testflow.runner import execute_both


def test_checkout_copy_excludes_secrets_and_mutable_state(tmp_path):
    original = tmp_path / "original"
    for relative in ("app", "bootstrap/cache", "config", "database", "public/build", "resources",
                     "routes", "vendor", "storage/logs"):
        (original / relative).mkdir(parents=True)
    names = (".env", "bootstrap/cache/config.php", "database/database.sqlite", "storage/logs/old.log",
             "public/build/manifest.json", "vendor/autoload.php", "artisan", "composer.json")
    for name in names:
        (original / name).write_text(name, encoding="utf-8")
    copy = tmp_path / "isolated"
    _copy_checkout(original, copy)
    for name in names[:4]:
        assert not (copy / name).exists()
    (copy / "artisan").write_text("local change", encoding="utf-8")
    assert (original / "artisan").read_text(encoding="utf-8") == "artisan"
    with pytest.raises(ValueError, match="fora do checkout"):
        with local_loredex(original, original / "scratch"):
            pytest.fail("Não deve executar com temporários dentro do checkout")
    assert not (original / "scratch").exists()


def test_counts_must_match_cases():
    record = {"schema": 1, "id": "a" * 32, "scenario": "normal", "started_at": "2026-01-01T00:00:00Z",
              "duration_ms": 0, "exit_code": 0, "status": "passed", "cases": [], "message": None,
              "counts": {"passed": 1, "failed": 0, "error": 0, "skipped": 0}}
    with pytest.raises(ValueError, match="contagens"):
        validate_run(record)


def test_both_suites_overlap_without_losing_a_nonzero_exit(monkeypatch, tmp_path):
    started = Barrier(2, timeout=2)

    def execute(root, scenario, *, suite, checkout=None, source=None):
        assert root == tmp_path
        started.wait()
        if suite == "cafe":
            assert scenario == "regressao" and checkout is None
            return 1
        assert scenario == "normal" and checkout == tmp_path / "checkout" and source == {"revision": "qa"}
        return 3

    monkeypatch.setattr("testflow.runner.execute", execute)
    assert execute_both(tmp_path, "regressao", tmp_path / "checkout", {"revision": "qa"}) == 3


@pytest.mark.skipif(shutil.which("php") is None, reason="PHP CLI indisponível")
def test_php_server_uses_front_controller_and_local_assets(tmp_path):
    (tmp_path / "index.php").write_text('<?php echo $_SERVER["REQUEST_URI"];', encoding="utf-8")
    assets = tmp_path / "build" / "assets"
    assets.mkdir(parents=True)
    (assets / "main.css").write_text("body {}", encoding="utf-8")
    environment = {key: os.environ[key] for key in ("PATH", "SystemRoot", "WINDIR") if key in os.environ}
    with _browser_server(shutil.which("php"), tmp_path, environment) as url:
        connection = HTTPConnection("127.0.0.1", urlsplit(url).port, timeout=2)
        try:
            connection.request("GET", "/api/me")
            assert connection.getresponse().read() == b"/api/me"
            connection.request("GET", "/build/assets/main.css")
            assert connection.getresponse().read() == b"body {}"
        finally:
            connection.close()
