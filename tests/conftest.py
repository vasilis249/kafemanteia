import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from kafemanteia import load_config


@pytest.fixture
def config():
    return load_config()


class FakeClaude:
    """Returns prepared answers and remembers what it was sent. No network."""

    fallback_used = False
    usd = 0.0

    def __init__(self, *answers):
        self.answers, self.sent, self.calls = list(answers), [], []

    def ask(self, purpose, *, system, content, schema, effort=None):
        self.sent.append({"purpose": purpose, "system": system, "content": content, "schema": schema})
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return schema.model_validate(answer(content) if callable(answer) else answer)


def text_of(content) -> str:
    return content if isinstance(content, str) else "\n".join(b["text"] for b in content if b["type"] == "text")


@pytest.fixture
def api_server(monkeypatch):
    """A local stand-in for the Messages API, so the real SDK code path is tested. Set `replies` first."""

    class Handler(BaseHTTPRequestHandler):
        replies, requests = [], []

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["content-length"])))
            Handler.requests.append((body, dict(self.headers)))
            reply = Handler.replies.pop(0)
            if isinstance(reply, int):
                self.send_response(reply)
                self.send_header("content-type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"type": "error", "error": {"type": "x", "message": "no"}}).encode())
                return
            text, stop = reply(body) if callable(reply) else reply
            usage = {"input_tokens": 1000, "output_tokens": 100, "cache_read_input_tokens": 500, "cache_creation_input_tokens": 0}
            message = {"id": "m", "type": "message", "role": "assistant", "model": body["model"], "content": [],
                       "stop_reason": None, "stop_sequence": None, "usage": usage}
            events = [("message_start", {"message": message})]
            if text:
                events += [
                    ("content_block_start", {"index": 0, "content_block": {"type": "text", "text": ""}}),
                    ("content_block_delta", {"index": 0, "delta": {"type": "text_delta", "text": text}}),
                    ("content_block_stop", {"index": 0}),
                ]
            events += [("message_delta", {"delta": {"stop_reason": stop, "stop_sequence": None}, "usage": usage}), ("message_stop", {})]
            self.send_response(200)
            self.send_header("content-type", "text/event-stream")
            self.end_headers()
            for name, data in events:
                self.wfile.write(f"event: {name}\ndata: {json.dumps({'type': name, **data})}\n\n".encode())

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    monkeypatch.setenv("ANTHROPIC_BASE_URL", f"http://127.0.0.1:{server.server_port}")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    yield Handler
    server.shutdown()
