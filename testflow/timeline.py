"""Project browser events onto a small set of fields safe for QA reports."""

import json
from urllib.parse import urlsplit

from selenium.common.exceptions import WebDriverException


def route_label(url):
    try:
        parts = urlsplit(url)
        if parts.scheme != "http" or parts.hostname != "127.0.0.1" or parts.username is not None:
            return None
        if parts.path in {"/", "/up", "/cart", "/checkout", "/catalog", "/confirmation"}:
            path = parts.path
        elif parts.path.startswith("/api/"):
            path = "/api/…"
        else:
            path = "/…"
        return f"http://127.0.0.1:{parts.port}{path}" if parts.port else f"http://127.0.0.1{path}"
    except (TypeError, ValueError):
        return None


def project_network(entries):
    events = []
    for entry in entries[-160:]:
        try:
            message = json.loads(entry.get("message", ""))["message"]
            if message["method"] == "Network.responseReceived":
                response = message["params"]["response"]
                url = route_label(response["url"])
                status = response["status"]
                if url and type(status) is int and 100 <= status <= 599:
                    events.append({"url": url, "status": status})
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
    return events[-30:]


def collect_timeline(browser):
    def read(operation, default):
        try:
            return operation()
        except (WebDriverException, OSError):
            return default

    size = read(lambda: browser.execute_script("return [innerWidth, innerHeight]"), None)
    console = read(lambda: browser.get_log("browser"), [])
    network = read(lambda: browser.get_log("performance"), [])
    return {
        "url": route_label(read(lambda: browser.current_url, "")),
        "viewport": size if isinstance(size, list) and len(size) == 2 and all(type(item) is int for item in size) else None,
        "console_levels": [entry["level"] for entry in console[-30:]
                           if entry.get("level") in {"DEBUG", "INFO", "WARNING", "SEVERE"}],
        "network": project_network(network),
    }
