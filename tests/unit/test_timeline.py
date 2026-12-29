import json

from testflow.timeline import project_network, route_label


def test_timeline_keeps_only_local_sanitized_network_fields():
    entry = {"message": json.dumps({"message": {"method": "Network.responseReceived", "params": {
        "response": {"url": "http://127.0.0.1:8080/api/identificador-privado?token=record",
                     "headers": {"Set-Cookie": "private"}, "status": 201},
    }}})}
    assert project_network([entry]) == [{"url": "http://127.0.0.1:8080/api/…", "status": 201}]
    assert route_label("https://externo.test/sessao") is None
