"""Optional bounded HTTP to literal loopback only; no proxies, redirects or tools."""

import http.client
import json
import os
import re
import socket
import threading
import time
from dataclasses import dataclass

from .response_validator import InvalidResponse, decode_json

HOST = "127.0.0.1"
PORT = 11434


class AIUnavailable(Exception):
    """Fixed, non-sensitive error code; never echo provider exception text."""


@dataclass(frozen=True)
class AIConfig:
    enabled: bool = False
    provider: str = "ollama"
    model: str = "qwen2.5:3b"
    timeout: int = 30
    max_response_bytes: int = 16384

    def __post_init__(self):
        if (
            self.provider != "ollama"
            or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,95}", self.model)
            or not 1 <= self.timeout <= 60
            or not 1024 <= self.max_response_bytes <= 65536
        ):
            raise AIUnavailable("invalid_configuration")
        # Cloud model suffixes must not trigger delegated remote inference.
        if "cloud" in self.model.lower():
            raise AIUnavailable("cloud_model_disallowed")

    @classmethod
    def from_environment(cls, requested: bool = False, disabled: bool = False):
        if disabled:
            return cls()
        enabled = os.environ.get("HUBGRARD_AI_ENABLED", "false")
        if not requested and enabled == "false":
            return cls()
        if enabled not in ("true", "false"):
            raise AIUnavailable("invalid_configuration")
        try:
            return cls(
                requested or enabled == "true",
                os.environ.get("HUBGRARD_AI_PROVIDER", "ollama"),
                os.environ.get("HUBGRARD_AI_MODEL", "qwen2.5:3b"),
                int(os.environ.get("HUBGRARD_AI_TIMEOUT", "30")),
                int(os.environ.get("HUBGRARD_AI_MAX_RESPONSE_BYTES", "16384")),
            )
        except ValueError:
            raise AIUnavailable("invalid_configuration") from None


class OllamaClient:
    def __init__(self, config: AIConfig):
        self.config = config

    def _request(self, path: str, payload: dict | None = None) -> dict:
        if path not in ("/api/chat", "/api/tags"):
            raise AIUnavailable("unsupported_endpoint")
        conn = http.client.HTTPConnection(HOST, PORT, timeout=self.config.timeout)
        timer = None
        deadline = time.monotonic() + self.config.timeout
        try:
            conn.connect()
            active_socket = conn.sock

            def abort():
                try:
                    active_socket.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass

            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise AIUnavailable("timeout")
            timer = threading.Timer(remaining, abort)
            timer.daemon = True
            timer.start()
            body = (
                json.dumps(payload, ensure_ascii=True, allow_nan=False).encode()
                if payload is not None
                else None
            )
            if body is not None and len(body) > 16384:
                raise AIUnavailable("request_limit")
            conn.request(
                "POST" if body is not None else "GET",
                path,
                body,
                {"Content-Type": "application/json", "Connection": "close"},
            )
            response = conn.getresponse()
            if response.status != 200:
                raise AIUnavailable("provider_unavailable")
            if response.getheader("Content-Encoding", "identity") != "identity":
                raise AIUnavailable("invalid_response")
            raw = response.read(self.config.max_response_bytes + 1)
            if time.monotonic() >= deadline:
                raise AIUnavailable("timeout")
            if len(raw) > self.config.max_response_bytes:
                raise AIUnavailable("response_limit")
            data = decode_json(raw)
            if not isinstance(data, dict):
                raise AIUnavailable("invalid_response")
            return data
        except (OSError, http.client.HTTPException, InvalidResponse, ValueError):
            raise AIUnavailable("provider_unavailable") from None
        finally:
            if timer is not None:
                timer.cancel()
            conn.close()

    def available(self) -> bool:
        data = self._request("/api/tags")
        models = data.get("models")
        if not isinstance(models, list):
            raise AIUnavailable("invalid_response")
        return any(
            isinstance(model, dict)
            and model.get("name") == self.config.model
            and not model.get("remote_host")
            and not model.get("remote_model")
            for model in models
        )

    def explain(self, messages: list[dict[str, str]]) -> str:
        data = self._request(
            "/api/chat",
            {
                "model": self.config.model,
                "messages": messages,
                "stream": False,
                "format": "json",
                "options": {"temperature": 0, "num_predict": 256},
            },
        )
        message = data.get("message")
        if (
            data.get("done") is not True
            or not isinstance(message, dict)
            or message.get("role") != "assistant"
            or message.get("tool_calls")
            or not isinstance(message.get("content"), str)
        ):
            raise AIUnavailable("invalid_response")
        return message["content"]
