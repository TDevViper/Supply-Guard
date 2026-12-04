from __future__ import annotations

import json
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from app.services import nlp_service


def _unused_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(autouse=True)
def reset_nlp_state(monkeypatch, tmp_path):
    """Isolate NLP cache, circuit-breaker state, sources, and SQLite DB between tests."""
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.sqlite3"))
    monkeypatch.setenv("DISABLE_LIVE_SOURCES", "1")
    with nlp_service._cache_lock:
        nlp_service._cache.clear()
    nlp_service._ollama_down_until = 0.0
    # Default to an unused port so tests never hit a real local Ollama instance.
    monkeypatch.setattr(nlp_service, "OLLAMA_BASE_URL", f"http://127.0.0.1:{_unused_port()}")
    yield
    with nlp_service._cache_lock:
        nlp_service._cache.clear()
    nlp_service._ollama_down_until = 0.0


@pytest.fixture
def disable_ollama(monkeypatch):
    """Force rule-based fallback without triggering any network connection."""
    monkeypatch.setattr(nlp_service, "_ollama_down_until", time.time() + 3600)


@pytest.fixture
def fake_ollama(monkeypatch):
    """Local HTTP server simulating Ollama /api/generate and /api/chat."""
    state = {
        "status": 200,
        "response_text": json.dumps({"risk": "medium", "category": "transport", "country": "Global"}),
        "chat_text": "Fake Ollama analyst reply.",
        "requests": [],
    }

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            length = int(self.headers.get("Content-Length", "0"))
            raw_body = self.rfile.read(length).decode("utf-8") if length else "{}"
            payload = json.loads(raw_body)
            state["requests"].append({"path": self.path, "payload": payload})

            self.send_response(state["status"])
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            if self.path == "/api/chat":
                body = {"message": {"content": state["chat_text"]}}
            else:
                body = {"response": state["response_text"]}
            self.wfile.write(json.dumps(body).encode("utf-8"))

        def log_message(self, format, *args):
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    monkeypatch.setattr(nlp_service, "OLLAMA_BASE_URL", f"http://127.0.0.1:{port}")
    monkeypatch.setattr(nlp_service, "OLLAMA_TIMEOUT", 2.0)
    nlp_service._ollama_down_until = 0.0

    try:
        yield state, f"http://127.0.0.1:{port}"
    finally:
        server.shutdown()
        server.server_close()
