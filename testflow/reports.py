"""Render an HTML report that can be opened without the dashboard."""

import base64

from flask import Flask, render_template

from .captures import verified_capture
from .records import CASE_LABELS, PHASES, RUN_LABELS, SUITES, display_duration, display_time, run_name


def register_presentation(app):
    app.add_template_filter(display_duration, "duration")
    app.add_template_filter(display_time, "local_time")
    app.jinja_env.globals.update(case_labels=CASE_LABELS, run_labels=RUN_LABELS,
                                 suites=SUITES, phases=PHASES, run_name=run_name)


def render_report(run, staging):
    app = Flask(__name__)
    register_presentation(app)
    images = {}
    for case in run["cases"]:
        filename = case["screenshot"]
        if filename:
            if data := verified_capture(staging / "screenshots", case):
                images[filename] = base64.b64encode(data).decode("ascii")
    with app.app_context():
        text = render_template("report.html", run=run, images=images)
    (staging / "report.html").write_text(text, encoding="utf-8")
