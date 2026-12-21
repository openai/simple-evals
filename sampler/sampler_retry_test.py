import http.server
import json
import os
import threading
import time
from unittest.mock import patch

import openai

from .chat_completion_sampler import ChatCompletionSampler
from .o_chat_completion_sampler import OChatCompletionSampler
from .responses_sampler import ResponsesSampler


class StatusServer:
    """A local server that answers requests with a sequence of HTTP statuses.

    Each request takes the next status; the last one repeats. A 200 answers
    with a minimal successful body for the endpoint that was called.
    """

    def __init__(self):
        self.statuses = [500]
        self.requests = 0
        server = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                self.rfile.read(int(self.headers.get("content-length", 0)))
                status = server.statuses[min(server.requests, len(server.statuses) - 1)]
                server.requests += 1
                if status == 200:
                    body = json.dumps(success_body(self.path)).encode()
                else:
                    body = json.dumps({"error": {"message": "test", "type": "test"}}).encode()
                self.send_response(status)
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


def success_body(path):
    """A minimal successful answer for the chat completions or responses endpoint."""
    if path.endswith("/responses"):
        return {
            "id": "resp_test",
            "object": "response",
            "created_at": 0,
            "model": "test",
            "status": "completed",
            "output": [
                {
                    "type": "message",
                    "id": "msg_test",
                    "role": "assistant",
                    "status": "completed",
                    "content": [{"type": "output_text", "text": "ok", "annotations": []}],
                }
            ],
            "parallel_tool_calls": False,
            "tool_choice": "auto",
            "tools": [],
            "usage": {"input_tokens": 1, "output_tokens": 1, "total_tokens": 2},
        }
    return {
        "id": "chatcmpl-test",
        "object": "chat.completion",
        "created": 0,
        "model": "test",
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": "ok"},
                "finish_reason": "stop",
            }
        ],
        "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
    }


def call_with_statuses(sampler, server, statuses, max_sleeps=100):
    """Call the sampler once; return (result or exception, waits slept)."""
    server.statuses = list(statuses)
    server.requests = 0
    waits = []

    def fake_sleep(seconds):
        waits.append(seconds)
        if len(waits) >= max_sleeps:
            raise RuntimeError(f"slept {max_sleeps} times, still retrying")

    real_sleep = time.sleep
    time.sleep = fake_sleep
    try:
        return sampler([{"role": "user", "content": "hi"}]), waits
    except Exception as e:
        return e, waits
    finally:
        time.sleep = real_sleep


def openai_samplers(server):
    samplers = [
        ChatCompletionSampler(model="test"),
        OChatCompletionSampler(model="test"),
        ResponsesSampler(model="test"),
    ]
    for sampler in samplers:
        sampler.client = openai.OpenAI(
            api_key="not-a-real-key", base_url=server.url + "/v1", max_retries=0
        )
    return samplers


# A fake key for the clients, and no proxy, so requests reach the local server.
LOCAL_ENV = {"OPENAI_API_KEY": "not-a-real-key", "NO_PROXY": "*", "no_proxy": "*"}


@patch.dict(os.environ, LOCAL_ENV)
def test_openai_samplers_stop_at_once_on_permanent_errors():
    with StatusServer() as server:
        for sampler in openai_samplers(server):
            for status, error in [
                (401, openai.AuthenticationError),
                (403, openai.PermissionDeniedError),
                (404, openai.NotFoundError),
            ]:
                raised, waits = call_with_statuses(sampler, server, [status])
                assert isinstance(raised, error), (type(sampler).__name__, status, raised)
                assert waits == [], (type(sampler).__name__, status, waits)
                assert server.requests == 1


@patch.dict(os.environ, LOCAL_ENV)
def test_openai_samplers_recover_after_transient_errors():
    with StatusServer() as server:
        for sampler in openai_samplers(server):
            result, waits = call_with_statuses(sampler, server, [429, 503, 200])
            name = type(sampler).__name__
            assert not isinstance(result, Exception), (name, result)
            assert result.response_text == "ok", (name, result)
            assert waits == [1, 2], (name, waits)
            assert server.requests == 3, (name, server.requests)


@patch.dict(os.environ, LOCAL_ENV)
def test_openai_samplers_stop_on_permanent_error_after_a_retry():
    with StatusServer() as server:
        for sampler in openai_samplers(server):
            raised, waits = call_with_statuses(sampler, server, [429, 404])
            name = type(sampler).__name__
            assert isinstance(raised, openai.NotFoundError), (name, raised)
            assert waits == [1], (name, waits)
            assert server.requests == 2, (name, server.requests)


if __name__ == "__main__":
    test_openai_samplers_stop_at_once_on_permanent_errors()
    test_openai_samplers_recover_after_transient_errors()
    test_openai_samplers_stop_on_permanent_error_after_a_retry()
