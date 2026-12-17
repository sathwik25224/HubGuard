import json

import pytest

from hubgrard.ai.ollama_client import AIConfig, AIUnavailable, OllamaClient


class FakeSocket:
    def shutdown(self, how):
        pass


class Response:
    status = 200
    data = b'{"models":[{"name":"qwen2.5:3b"}]}'

    def getheader(self, name, default=None):
        return default

    def read(self, size):
        return self.data[:size]


class Connection:
    calls = []
    response = Response()
    closed = False

    def __init__(self, host, port, timeout):
        self.calls.append((host, port, timeout))
        self.sock = FakeSocket()

    def connect(self):
        pass

    def request(self, *args):
        self.calls.append(args)

    def getresponse(self):
        return self.response

    def close(self):
        self.closed = True


@pytest.fixture
def transport(monkeypatch):
    Connection.calls = []
    Connection.response = Response()
    monkeypatch.setattr(
        "hubgrard.ai.ollama_client.http.client.HTTPConnection", Connection
    )
    return Connection


def test_fixed_loopback_and_ignored_proxies(transport, monkeypatch):
    monkeypatch.setenv("HTTP_PROXY", "http://evil.invalid:9999")
    monkeypatch.setenv("HUBGRARD_AI_ENDPOINT", "http://evil.invalid:9999")
    assert OllamaClient(AIConfig()).available()
    assert transport.calls[0] == ("127.0.0.1", 11434, 30)
    assert transport.calls[1][0:2] == ("GET", "/api/tags")


@pytest.mark.parametrize("status", [301, 302, 307, 308, 400, 500])
def test_no_redirect_or_http_error_followup(transport, status):
    transport.response.status = status
    with pytest.raises(AIUnavailable):
        OllamaClient(AIConfig()).available()
    assert len(transport.calls) == 2


def test_response_size_limit(transport):
    transport.response.data = b"x" * 16385
    with pytest.raises(AIUnavailable, match="response_limit"):
        OllamaClient(AIConfig()).available()


@pytest.mark.parametrize(
    "payload", [b"not json", b"[]", b'{"models":"bad"}', b'{"models":[],"models":[]}']
)
def test_bad_server_data(transport, payload):
    transport.response.data = payload
    with pytest.raises(AIUnavailable):
        OllamaClient(AIConfig()).available()


def test_unavailable_and_timeout(transport, monkeypatch):
    def timeout(self):
        raise TimeoutError("PRIVATE_SERVER_ERROR")

    monkeypatch.setattr(Connection, "connect", timeout)
    with pytest.raises(AIUnavailable) as e:
        OllamaClient(AIConfig()).available()
    assert "PRIVATE" not in str(e.value)


def test_chat_payload_and_response(transport):
    transport.response.data = json.dumps(
        {
            "done": True,
            "message": {
                "role": "assistant",
                "content": '{"explanation_ids":["validate"]}',
            },
        }
    ).encode()
    result = OllamaClient(AIConfig()).explain(
        [{"role": "system", "content": "trusted"}]
    )
    payload = json.loads(transport.calls[1][2])
    assert payload["stream"] is False and "tools" not in payload
    assert "validate" in result


def test_rejects_tool_calls(transport):
    transport.response.data = json.dumps(
        {
            "done": True,
            "message": {
                "role": "assistant",
                "content": "{}",
                "tool_calls": [{"name": "evil"}],
            },
        }
    ).encode()
    with pytest.raises(AIUnavailable):
        OllamaClient(AIConfig()).explain([])


def test_deadline_interrupts_socket_and_discards_result(transport, monkeypatch):
    from hubgrard.ai import ollama_client

    shutdown = []
    monkeypatch.setattr(FakeSocket, "shutdown", lambda self, how: shutdown.append(how))

    class Timer:
        def __init__(self, seconds, callback):
            self.callback = callback

        def start(self):
            self.callback()

        def cancel(self):
            pass

    monkeypatch.setattr(ollama_client.threading, "Timer", Timer)
    ticks = iter([0, 0, 31])
    monkeypatch.setattr(ollama_client.time, "monotonic", lambda: next(ticks))
    with pytest.raises(AIUnavailable, match="timeout"):
        OllamaClient(AIConfig()).available()
    assert shutdown


def test_encoded_and_cloud_responses_refused(transport):
    transport.response.getheader = lambda *args: "gzip"
    with pytest.raises(AIUnavailable, match="invalid_response"):
        OllamaClient(AIConfig()).available()
    transport.response = Response()
    transport.response.data = (
        b'{"models":[{"name":"qwen2.5:3b","remote_host":"remote"}]}'
    )
    assert not OllamaClient(AIConfig()).available()
