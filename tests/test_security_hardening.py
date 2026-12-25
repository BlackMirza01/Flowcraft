import socket

import pytest
from fastapi.testclient import TestClient
from flowcraft.engine.expressions import ExpressionError, render_expression
from flowcraft.engine.nodes import http_node


def _fake_dns(*addresses):
    def fake(host, port, *args, **kwargs):
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (addr, 0)) for addr in addresses]

    return fake


def test_name_resolving_to_a_private_address_is_blocked(monkeypatch):
    monkeypatch.setattr(socket, "getaddrinfo", _fake_dns("10.0.0.7"))
    with pytest.raises(http_node.PrivateIPBlocked):
        http_node.build_target("https://internal.example.com/")


def test_mixed_public_and_private_answers_are_blocked(monkeypatch):
    monkeypatch.setattr(socket, "getaddrinfo", _fake_dns("93.184.216.34", "127.0.0.1"))
    with pytest.raises(http_node.PrivateIPBlocked):
        http_node.build_target("https://rebind.example.com/")


def test_request_connects_to_the_validated_address(monkeypatch):
    monkeypatch.setattr(socket, "getaddrinfo", _fake_dns("93.184.216.34"))
    target = http_node.build_target("https://api.example.com:8443/v1?x=1")
    assert target.url == "https://93.184.216.34:8443/v1?x=1"
    assert target.headers == {"Host": "api.example.com:8443"}
    assert target.extensions == {"sni_hostname": "api.example.com"}


def test_non_http_schemes_are_refused():
    with pytest.raises(ValueError):
        http_node.build_target("file:///etc/passwd")


@pytest.mark.parametrize(
    "template",
    ["{{ 'a' * 50000000 }}", "{{ [0] * 1000000000 }}", "{{ 10 ** 100000 }}"],
)
def test_expression_size_limits(template):
    with pytest.raises(ExpressionError):
        render_expression(template, {})


def test_normal_arithmetic_and_repetition_still_work():
    assert render_expression("{{ 6 * 7 }} {{ 'ab' * 3 }}", {}) == "42 ababab"


def _make_webhook(client: TestClient, headers):
    wf = client.post(
        "/api/workflows",
        headers=headers,
        json={
            "name": "hook test",
            "nodes": [
                {"id": "w", "type": "webhook", "data": {"type": "webhook"}},
                {
                    "id": "s",
                    "type": "slack",
                    "data": {"type": "slack", "config": {"channel": "#t", "text": "hi"}},
                },
            ],
            "edges": [{"id": "e", "source": "w", "target": "s"}],
        },
    )
    assert wf.status_code == 201, wf.text
    wh = client.post(f"/api/workflows/{wf.json()['id']}/webhooks", headers=headers)
    assert wh.status_code == 201, wh.text
    return wh.json()


def test_webhook_rejects_wrong_and_non_ascii_secrets(client, auth_header):
    wh = _make_webhook(client, auth_header)
    url = f"/api/hooks/{wh['path_token']}"
    assert client.post(url, json={}, headers={"X-Flowcraft-Secret": "wrong"}).status_code == 401
    odd = client.post(url, json={}, headers={"X-Flowcraft-Secret": "caf\u00e9".encode("latin-1")})
    assert odd.status_code == 401


def test_webhook_rejects_oversized_payload(client, auth_header, monkeypatch):
    from flowcraft.config import get_settings

    monkeypatch.setattr(get_settings(), "max_webhook_body_bytes", 100)
    wh = _make_webhook(client, auth_header)
    r = client.post(
        f"/api/hooks/{wh['path_token']}",
        headers={"X-Flowcraft-Secret": wh["secret"]},
        content=b"x" * 500,
    )
    assert r.status_code == 413


def test_webhook_still_accepts_a_valid_call(client, auth_header):
    wh = _make_webhook(client, auth_header)
    r = client.post(
        f"/api/hooks/{wh['path_token']}",
        headers={"X-Flowcraft-Secret": wh["secret"]},
        json={"order_id": "A-1"},
    )
    assert r.status_code == 202
