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
    """A local server that answers every request with one HTTP status."""

    def __init__(self):
        self.status = 500
        self.requests = 0
        server = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                self.rfile.read(int(self.headers.get("content-length", 0)))
                server.requests += 1
                body = json.dumps({"error": {"message": "test", "type": "test"}}).encode()
                self.send_response(server.status)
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


def call_with_status(sampler, server, status, max_sleeps=100):
    """Call the sampler once; return (exception raised, waits slept)."""
    server.status = status
    server.requests = 0
    waits = []

    def fake_sleep(seconds):
        waits.append(seconds)
        if len(waits) >= max_sleeps:
            raise RuntimeError(f"slept {max_sleeps} times, still retrying")

    real_sleep = time.sleep
    time.sleep = fake_sleep
    try:
        sampler([{"role": "user", "content": "hi"}])
    except Exception as e:
        return e, waits
    finally:
        time.sleep = real_sleep
    return None, waits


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
                raised, waits = call_with_status(sampler, server, status)
                assert isinstance(raised, error), (type(sampler).__name__, status, raised)
                assert waits == [], (type(sampler).__name__, status, waits)
                assert server.requests == 1


if __name__ == "__main__":
    test_openai_samplers_stop_at_once_on_permanent_errors()
