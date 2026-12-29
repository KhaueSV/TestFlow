"""Prepare a local checkout of the LoreDex Laravel application for QA."""

import base64
import os
import re
import secrets
import shutil
import socket
import subprocess
from contextlib import contextmanager
from http.client import HTTPConnection, HTTPException
from pathlib import Path
from tempfile import TemporaryDirectory, gettempdir
from time import monotonic, sleep
from urllib.parse import urlsplit


def loredex_source(checkout):
    if not (checkout / "artisan").is_file() or not (checkout / "resources/js/components/App.jsx").is_file():
        raise ValueError("Informe a pasta da cópia local do LoreDex.")
    try:
        revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=checkout, text=True).strip()
        changed = subprocess.check_output(
            ["git", "status", "--porcelain", "--untracked-files=no"], cwd=checkout, text=True,
        )
    except (OSError, subprocess.SubprocessError) as error:
        raise ValueError("O Git não conseguiu identificar a revisão do LoreDex.") from error
    if not re.fullmatch(r"[a-f0-9]{40}", revision):
        raise ValueError("O Git retornou uma revisão inválida.")
    return {"revision": revision, "tracked_changes": bool(changed.strip())}


@contextmanager
def _local_caches(checkout, scratch):
    folder = Path(gettempdir()) if os.name == "nt" else scratch
    prefix = f"testflow-{secrets.token_hex(12)}"
    paths = {
        f"APP_{kind.upper()}_CACHE": folder / f"{prefix}-{kind}.php"
        for kind in ("config", "packages", "services", "routes", "events")
    }
    configured = {}
    for key, path in paths.items():
        if os.name != "nt":
            configured[key] = str(path)
        elif checkout.drive.lower() == path.drive.lower():
            # Laravel treats a root-relative Windows path as absolute.
            configured[key] = str(Path(path.root, *path.parts[1:]))
        else:
            configured[key] = "\\\\?\\" + str(path)
    try:
        yield configured
    finally:
        for path in paths.values():
            path.unlink(missing_ok=True)


@contextmanager
def _browser_server(php, public, environment):
    health = "/__testflow_" + secrets.token_hex(16)
    router = Path(__file__).with_name("loredex-router.php")
    for _ in range(3):
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
        address = f"127.0.0.1:{port}"
        base_url = f"http://{address}"
        server_env = {**environment, "APP_URL": base_url, "TESTFLOW_HEALTH_PATH": health}
        process = subprocess.Popen(
            [php, "-S", address, "-t", str(public), str(router)], cwd=public, env=server_env,
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        try:
            if _server_ready(process, port, health):
                yield base_url
                return
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
    raise RuntimeError("O servidor local do PHP não iniciou após três tentativas de preparação.")


def _server_ready(process, port, health):
    deadline = monotonic() + 4
    while process.poll() is None and monotonic() < deadline:
        connection = HTTPConnection("127.0.0.1", port, timeout=0.25)
        try:
            connection.request("GET", health)
            response = connection.getresponse()
            if response.status == 200 and response.read(128) == health.encode("ascii"):
                return True
        except (OSError, HTTPException):
            pass
        finally:
            connection.close()
        sleep(0.05)
    return False


@contextmanager
def local_loredex(checkout, scratch):
    if not (checkout / "vendor/autoload.php").is_file() or not (checkout / "public/build/manifest.json").is_file():
        raise RuntimeError("Prepare a cópia do LoreDex com composer install, npm ci e npm run build.")
    if (checkout / "public/hot").exists():
        raise RuntimeError("Use uma cópia dedicada com o build local do Vite e sem o arquivo public/hot.")
    scratch = scratch.resolve()
    original = checkout.resolve()
    if scratch.is_relative_to(original):
        raise ValueError("O diretório temporário precisa ficar fora do checkout do LoreDex.")
    if os.name == "nt":
        system_temp = Path(gettempdir()).resolve()
        if not system_temp.is_relative_to(original) and len(str(system_temp)) < len(str(scratch)):
            scratch = system_temp
    scratch.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="ld-", dir=scratch) as temporary:
        workspace = Path(temporary)
        copy = workspace / "app"
        _copy_checkout(checkout, copy)
        with _run_local_copy(copy, workspace) as url:
            yield url


def _copy_checkout(checkout, destination):
    # Laravel needs its source, installed packages and compiled Vite assets.
    directories = ("app", "bootstrap", "config", "database", "public", "resources", "routes", "vendor")

    def ignored(directory, names):
        base = Path(directory)
        return [name for name in names if name.startswith((".env", ".git"))
                or name in {"node_modules", "storage", "hot"}
                or base.name == "database" and ".sqlite" in name
                or base == checkout / "bootstrap/cache" and name.endswith(".php")
                or (base / name).is_symlink() or (base / name).is_junction()]

    destination.mkdir()
    for name in directories:
        source = checkout / name
        if source.is_symlink() or source.is_junction():
            raise RuntimeError(f"O diretório {name} precisa estar dentro da cópia local do LoreDex.")
        shutil.copytree(source, destination / name, ignore=ignored)
    for name in ("artisan", "composer.json"):
        source = checkout / name
        if source.is_symlink() or source.is_junction():
            raise RuntimeError(f"O arquivo {name} precisa estar dentro da cópia local do LoreDex.")
        shutil.copyfile(source, destination / name)
    for folder in ("framework/cache/data", "framework/sessions", "framework/views", "logs", "app/private"):
        (destination / "storage" / folder).mkdir(parents=True, exist_ok=True)


@contextmanager
def _run_local_copy(checkout, scratch):
    database = scratch / "loredex.sqlite"
    database.touch(exist_ok=False)
    views = scratch / "views"
    views.mkdir()
    inherited = ("PATH", "PATHEXT", "SystemRoot", "WINDIR", "TEMP", "TMP", "TMPDIR", "LANG", "LC_ALL")
    environment = {
        **{key: os.environ[key] for key in inherited if key in os.environ},
        "APP_ENV": "testing", "APP_DEBUG": "false",
        "APP_MAINTENANCE_DRIVER": "file", "VIEW_COMPILED_PATH": str(views),
        "APP_KEY": "base64:" + base64.b64encode(secrets.token_bytes(32)).decode("ascii"),
        "DB_CONNECTION": "sqlite", "DB_DATABASE": str(database), "DB_URL": "",
        "SESSION_DRIVER": "file", "CACHE_STORE": "array", "QUEUE_CONNECTION": "sync",
        "MAIL_MAILER": "array", "BCRYPT_ROUNDS": "4", "LOG_CHANNEL": "stderr",
    }
    php = shutil.which("php")
    if php is None:
        raise RuntimeError("Disponibilize o executável PHP CLI no PATH.")
    with _local_caches(checkout, scratch) as caches:
        environment.update(caches)
        environment["APP_URL"] = "http://127.0.0.1"
        migration = subprocess.run(
            [php, "artisan", "migrate", "--force", "--no-interaction"], cwd=checkout,
            env=environment, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60,
        )
        if migration.returncode:
            raise RuntimeError("Falha ao migrar o SQLite temporário da cópia de QA.")
        with _browser_server(php, checkout / "public", environment) as base_url:
            port = urlsplit(base_url).port
            connection = HTTPConnection("127.0.0.1", port, timeout=20)
            try:
                connection.request("GET", "/up")
                response = connection.getresponse()
                response.read()
                if response.status != 200:
                    raise RuntimeError(f"A rota de saúde do LoreDex respondeu com HTTP {response.status}.")
            finally:
                connection.close()
            yield base_url
