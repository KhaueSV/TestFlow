import json
import os
from http.client import HTTPConnection, HTTPException

import pytest
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service


class LoopbackChromeService(Service):
    """Keep ChromeDriver's readiness and shutdown requests on local HTTP."""

    @property
    def service_url(self):
        return f"http://127.0.0.1:{self.port}"

    def _request(self, path):
        connection = HTTPConnection("127.0.0.1", self.port, timeout=1)
        try:
            connection.request("GET", path)
            response = connection.getresponse()
            return response.read() if response.status == 200 else b""
        except (OSError, HTTPException):
            return b""
        finally:
            connection.close()

    def is_connectable(self):
        result = self._request("/status")
        return bool(result) and json.loads(result).get("value", {}).get("ready") is True

    def send_remote_shutdown_command(self):
        self._request("/shutdown")


@pytest.fixture
def driver(pytestconfig):
    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--window-size=1120,760")
    options.add_argument("--lang=pt-BR")
    options.add_argument("--no-proxy-server")
    options.set_capability("goog:loggingPrefs", {"browser": "ALL", "performance": "ALL"})
    loredex = pytestconfig.getoption("--tf-loredex-checkout")
    if loredex:
        options.add_argument("--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1")
        options.page_load_strategy = "none"
    if os.environ.get("TESTFLOW_CONTAINER") == "1":
        options.add_argument("--no-sandbox")
    if chrome := os.environ.get("TESTFLOW_CHROME"):
        options.binary_location = chrome
    service = LoopbackChromeService(executable_path=os.environ.get("TESTFLOW_CHROMEDRIVER"))
    browser = webdriver.Chrome(service=service, options=options)
    try:
        browser.set_page_load_timeout(12)
        if loredex:
            browser.execute_cdp_cmd("Network.enable", {})
            browser.execute_cdp_cmd("Network.setBlockedURLs", {"urls": ["https://*"]})
        yield browser
    finally:
        browser.quit()
