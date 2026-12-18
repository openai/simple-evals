import http.server
import json
import os
import threading
from unittest.mock import patch

import anthropic

from .claude_sampler import ClaudeCompletionSampler


class MessagesServer:
    """A local server that answers every Messages request with `self.content` and keeps the request bodies."""

    def __init__(self):
        self.bodies = []
        self.content = [{"type": "text", "text": "hi"}]
        server = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                raw = self.rfile.read(int(self.headers.get("content-length", 0)))
                server.bodies.append(json.loads(raw))
                body = json.dumps(
                    {
                        "id": "msg_test",
                        "type": "message",
                        "role": "assistant",
                        "model": "test",
                        "content": server.content,
                        "stop_reason": "end_turn",
                        "stop_sequence": None,
                        "usage": {"input_tokens": 1, "output_tokens": 1},
                    }
                ).encode()
                self.send_response(200)
                self.send_header("content-type", "application/json")
                self.send_header("content-length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        self.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.httpd.server_port}"

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.httpd.shutdown()
        self.httpd.server_close()


def local_sampler(server, **kwargs):
    sampler = ClaudeCompletionSampler(model="test", **kwargs)
    sampler.client = anthropic.Anthropic(
        api_key="not-a-real-key", base_url=server.url, max_retries=0
    )
    return sampler


# A fake key for the client, and no proxy, so requests reach the local server.
LOCAL_ENV = {"ANTHROPIC_API_KEY": "not-a-real-key", "NO_PROXY": "*", "no_proxy": "*"}
SYSTEM_MESSAGES = [None, "Be brief."]


@patch.dict(os.environ, LOCAL_ENV)
def test_claude_sampler_works_with_installed_anthropic():
    # anthropic 1.0.0 removed `temperature` from messages.create, and API version
    # 2026-10-21 (sent by anthropic 2.0.0 and later) rejects it on every model.
    with MessagesServer() as server:
        for system_message in SYSTEM_MESSAGES:
            server.bodies.clear()
            sampler = local_sampler(server, system_message=system_message)
            response = sampler([{"role": "user", "content": "hello"}])
            assert response.response_text == "hi"
            assert len(server.bodies) == 1
            assert "temperature" not in server.bodies[0], server.bodies[0]


@patch.dict(os.environ, LOCAL_ENV)
def test_claude_sampler_still_sends_an_explicit_temperature():
    with MessagesServer() as server:
        for system_message in SYSTEM_MESSAGES:
            server.bodies.clear()
            sampler = local_sampler(server, system_message=system_message, temperature=0.0)
            response = sampler([{"role": "user", "content": "hello"}])
            assert response.response_text == "hi"
            assert server.bodies[0]["temperature"] == 0.0, server.bodies[0]


@patch.dict(os.environ, LOCAL_ENV)
def test_claude_sampler_reads_temperature_at_each_call():
    # Changing the attribute between calls must change the next request.
    with MessagesServer() as server:
        for system_message in SYSTEM_MESSAGES:
            server.bodies.clear()
            sampler = local_sampler(server, system_message=system_message, temperature=0.0)
            sampler([{"role": "user", "content": "hello"}])
            sampler.temperature = 0.7
            sampler([{"role": "user", "content": "hello"}])
            sampler.temperature = None
            sampler([{"role": "user", "content": "hello"}])
            sent = [body.get("temperature", "not sent") for body in server.bodies]
            assert sent == [0.0, 0.7, "not sent"], sent


THINKING = {"type": "thinking", "thinking": "Let me work it out.", "signature": "sig"}
REDACTED_THINKING = {"type": "redacted_thinking", "data": "opaque"}


def answer_for(content):
    with MessagesServer() as server:
        server.content = content
        return local_sampler(server)([{"role": "user", "content": "hello"}])


@patch.dict(os.environ, LOCAL_ENV)
def test_claude_sampler_reads_a_text_only_reply():
    assert answer_for([{"type": "text", "text": "hi"}]).response_text == "hi"


@patch.dict(os.environ, LOCAL_ENV)
def test_claude_sampler_skips_thinking_before_the_text():
    # A reply where the model thinks starts with a thinking block.
    content = [THINKING, REDACTED_THINKING, {"type": "text", "text": "Answer: B"}]
    assert answer_for(content).response_text == "Answer: B"


@patch.dict(os.environ, LOCAL_ENV)
def test_claude_sampler_joins_several_text_blocks_in_order():
    content = [
        {"type": "text", "text": "The answer "},
        THINKING,
        {"type": "text", "text": "is B."},
    ]
    assert answer_for(content).response_text == "The answer is B."


@patch.dict(os.environ, LOCAL_ENV)
def test_claude_sampler_says_so_when_a_reply_has_no_text():
    try:
        answer_for([THINKING])
    except ValueError as e:
        assert "no text block" in str(e) and "thinking" in str(e), e
    else:
        raise AssertionError("a reply with no text block returned an answer")


if __name__ == "__main__":
    test_claude_sampler_works_with_installed_anthropic()
    test_claude_sampler_still_sends_an_explicit_temperature()
    test_claude_sampler_reads_temperature_at_each_call()
    test_claude_sampler_reads_a_text_only_reply()
    test_claude_sampler_skips_thinking_before_the_text()
    test_claude_sampler_joins_several_text_blocks_in_order()
    test_claude_sampler_says_so_when_a_reply_has_no_text()
