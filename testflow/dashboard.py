"""Read-only dashboard for runs published by the command-line runner."""

from flask import Flask, Response, abort, render_template, request, send_from_directory

from .captures import verified_capture
from .records import RUN_LABELS, SUITES, artifacts_root, list_runs, read_run
from .reports import register_presentation

FILES = {
    "report.html": ("Relatório HTML", "text/html"),
    "junit.xml": ("JUnit XML", "application/xml"),
    "run.json": ("Dados JSON", "application/json"),
    "pytest.log": ("Log do Pytest", "text/plain"),
}


def create_app(root=None):
    app = Flask(__name__)
    app.config["TRUSTED_HOSTS"] = ["127.0.0.1", "localhost", "[::1]"]
    root = artifacts_root() if root is None else root
    register_presentation(app)

    @app.after_request
    def security_headers(response):
        response.headers["Content-Security-Policy"] = (
            "default-src 'none'; style-src 'self'; img-src 'self'; "
            "base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
        )
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        if request.endpoint != "static":
            response.headers["Cache-Control"] = "no-store"
        return response

    def find_run(run_id):
        run = read_run(root, run_id)
        if run is None:
            abort(404)
        return run

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.get("/")
    def home():
        runs = list_runs(root)
        suite = request.args.get("suite", "all")
        if suite in SUITES:
            runs = [run for run in runs if run["suite"] == suite]
        else:
            suite = "all"
        active = request.args.get("status", "all")
        if active not in RUN_LABELS:
            active = "all"
        summary = {status: sum(run["status"] == status for run in runs) for status in RUN_LABELS}
        visible = [run for run in runs if active == "all" or run["status"] == active]
        return render_template("dashboard.html", total=len(runs), summary=summary,
                               active=active, selected_suite=suite, runs=visible[:30])

    @app.get("/runs/<run_id>")
    def detail(run_id):
        run = find_run(run_id)
        available = {key: value[0] for key, value in FILES.items() if (root / run_id / key).is_file()}
        return render_template("run.html", run=run, files=available, total=sum(run["counts"].values()))

    @app.get("/runs/<run_id>/files/<filename>")
    def download(run_id, filename):
        find_run(run_id)
        if filename not in FILES:
            abort(404)
        return send_from_directory(root / run_id, filename, mimetype=FILES[filename][1],
                                   as_attachment=True, download_name=f"testflow-{run_id[:8]}-{filename}")

    @app.get("/runs/<run_id>/screenshots/<filename>")
    def screenshot(run_id, filename):
        run = find_run(run_id)
        case = next((case for case in run["cases"] if case["screenshot"] == filename), None)
        if case is None:
            abort(404)
        data = verified_capture(root / run_id / "screenshots", case)
        if data is None:
            abort(404)
        headers = {"X-Evidence-SHA256": case["evidence"]["sha256"]} if "evidence" in case else {}
        return Response(data, mimetype="image/png", headers=headers)

    return app
