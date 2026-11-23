from threading import Thread

import pytest
from werkzeug.serving import make_server

from testflow.demo import create_demo


@pytest.fixture(scope="session")
def store_url(pytestconfig):
    scenario = pytestconfig.getoption("--tf-scenario")
    server = make_server("127.0.0.1", 0, create_demo(scenario), threaded=True)
    thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        thread.join()
        server.server_close()
