"""Prepare a local checkout of the LoreDex Laravel application for QA."""

import base64
import gzip
import io
import os
import re
import secrets
import shutil
import subprocess
from contextlib import contextmanager
from http.client import HTTPConnection
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import gettempdir
from threading import Thread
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
def _browser_server(php_cgi, public, environment):
    ignored = {"connection", "content-length", "keep-alive", "transfer-encoding",
               "proxy-connection", "te", "trailer", "upgrade"}

    class Gateway(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=public, **kwargs)

        def log_message(self, _format, *_args):
            pass

        def is_asset(self):
            path = urlsplit(self.path).path
            return path.startswith(("/build/assets/", "/images/")) or path in ("/logo.png", "/favicon.ico")

        def send_head(self):
            asset = Path(self.translate_path(self.path)).resolve()
            if not asset.is_relative_to(public) or not asset.is_file():
                self.send_error(404)
                return None
            if asset.suffix in {".js", ".css"} and "gzip" in self.headers.get("Accept-Encoding", ""):
                payload = gzip.compress(asset.read_bytes(), compresslevel=5)
                self.send_response(200)
                self.send_header("Content-Type", self.guess_type(str(asset)))
                self.send_header("Content-Encoding", "gzip")
                self.send_header("Content-Length", str(len(payload)))
                self.send_header("Vary", "Accept-Encoding")
                self.end_headers()
                return io.BytesIO(payload)
            return super().send_head()

        def do_GET(self):
            if self.is_asset():
                return super().do_GET()
            return self.dispatch()

        def do_HEAD(self):
            if self.is_asset():
                return super().do_HEAD()
            return self.dispatch()

        def dispatch(self):
            try:
                length = int(self.headers.get("Content-Length", 0))
            except ValueError:
                self.send_error(400)
                return
            if self.headers.get("Transfer-Encoding") or not 0 <= length <= 1048576:
                self.send_error(400)
                return
            body = self.rfile.read(length) if length else b""
            headers = {
                f"HTTP_{key.upper().replace('-', '_')}": value for key, value in self.headers.items()
                if key.lower() not in ignored | {"content-type", "proxy"}
            }
            request_env = {
                **environment, **headers, "REDIRECT_STATUS": "200", "GATEWAY_INTERFACE": "CGI/1.1",
                "SCRIPT_FILENAME": str(public / "index.php"), "SCRIPT_NAME": "/index.php",
                "DOCUMENT_ROOT": str(public), "REQUEST_URI": self.path,
                "REQUEST_METHOD": self.command, "QUERY_STRING": urlsplit(self.path).query,
                "SERVER_PROTOCOL": self.request_version, "SERVER_NAME": "127.0.0.1",
                "SERVER_PORT": str(self.server.server_port), "REMOTE_ADDR": "127.0.0.1",
                "CONTENT_LENGTH": str(length), "CONTENT_TYPE": self.headers.get("Content-Type", ""),
            }
            try:
                result = subprocess.run(
                    [php_cgi, "-d", "display_errors=stderr"], cwd=public, env=request_env,
                    input=body, capture_output=True, timeout=20,
                )
            except (OSError, subprocess.TimeoutExpired):
                self.send_error(502, "Processo PHP indisponivel")
                return
            first, separator, payload = result.stdout.partition(b"\r\n\r\n")
            if not separator:
                first, separator, payload = result.stdout.partition(b"\n\n")
            if result.returncode or not separator:
                self.send_error(502, "Resposta CGI invalida")
                return
            status = 200
            response_headers = []
            for line in first.decode("latin-1").splitlines():
                key, separator, value = line.partition(":")
                if not separator or not re.fullmatch(r"[A-Za-z0-9-]+", key):
                    continue
                if key.lower() == "status":
                    status = int(value.strip().split()[0])
                elif key.lower() not in ignored:
                    response_headers.append((key, value.strip()))
            self.send_response_only(status)
            for key, value in response_headers:
                self.send_header(key, value)
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            if self.command != "HEAD":
                try:
                    self.wfile.write(payload)
                except (BrokenPipeError, ConnectionAbortedError, ConnectionResetError):
                    pass

        do_POST = dispatch

    with ThreadingHTTPServer(("127.0.0.1", 0), Gateway) as gateway:
        worker = Thread(target=gateway.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        worker.start()
        try:
            yield f"http://127.0.0.1:{gateway.server_port}"
        finally:
            gateway.shutdown()
            worker.join()


@contextmanager
def local_loredex(checkout, scratch):
    if not (checkout / "vendor/autoload.php").is_file() or not (checkout / "public/build/manifest.json").is_file():
        raise RuntimeError("Prepare a cópia do LoreDex com composer install, npm ci e npm run build.")
    if (checkout / "public/hot").exists():
        raise RuntimeError("Use uma cópia dedicada com o build local do Vite e sem o arquivo public/hot.")
    php_cgi = shutil.which("php-cgi")
    if php_cgi is None:
        raise RuntimeError("Disponibilize o executável php-cgi com pdo_sqlite no PATH.")
    database = scratch / "loredex.sqlite"
    database.touch(exist_ok=False)
    views = scratch / "views"
    views.mkdir()
    environment = {
        **os.environ, "APP_ENV": "testing", "APP_DEBUG": "false",
        "APP_MAINTENANCE_DRIVER": "file", "VIEW_COMPILED_PATH": str(views),
        "APP_KEY": "base64:" + base64.b64encode(secrets.token_bytes(32)).decode("ascii"),
        "DB_CONNECTION": "sqlite", "DB_DATABASE": str(database), "DB_URL": "",
        "SESSION_DRIVER": "array", "CACHE_STORE": "array", "QUEUE_CONNECTION": "sync",
        "MAIL_MAILER": "array", "BCRYPT_ROUNDS": "4", "LOG_CHANNEL": "stderr",
    }
    with _local_caches(checkout, scratch) as caches, _browser_server(php_cgi, checkout / "public", environment) as base_url:
        environment.update(caches)
        environment["APP_URL"] = base_url
        migration = subprocess.run(
            ["php", "artisan", "migrate", "--force", "--no-interaction"], cwd=checkout,
            env=environment, capture_output=True, encoding="utf-8", errors="replace", timeout=60,
        )
        if migration.returncode:
            raise RuntimeError("Falha ao migrar o SQLite temporário.\n" + migration.stdout + migration.stderr)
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
