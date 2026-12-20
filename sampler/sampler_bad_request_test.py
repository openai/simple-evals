import http.server
import json
import os
import threading
from unittest.mock import patch

import openai

from .chat_completion_sampler import ChatCompletionSampler
from .o_chat_completion_sampler import OChatCompletionSampler
from .responses_sampler import ResponsesSampler

UNSUPPORTED = "unsupported_parameter"
# What each sampler returns in place of an answer when it keeps going after a 400.
STAND_INS = {
    "ChatCompletionSampler": "No response (bad request).",
    "OChatCompletionSampler": "",
    "ResponsesSampler": "",
}


class BadRequestServer:
    """A local server that answers every request with a 400 carrying `self.error`."""

    def __init__(self):
        self.error = {}
        self.bodies = []
        server = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                raw = self.rfile.read(int(self.headers.get("content-length", 0)))
                server.bodies.append(json.loads(raw))
                body = json.dumps({"error": server.error}).encode()
                self.send_response(400)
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


def error(param="absent", code=UNSUPPORTED, type="invalid_request_error"):
    """An error body; param="absent" leaves the `param` key out."""
    body = {"message": "test", "type": type, "code": code}
    if param != "absent":
        body["param"] = param
    return body


def call(sampler, server, error_body):
    """Call the sampler once against a 400 with `error_body`; return (exception, response)."""
    server.error = error_body
    server.bodies.clear()
    try:
        return None, sampler([{"role": "user", "content": "hi"}])
    except openai.BadRequestError as e:
        return e, None


def local(sampler, server):
    sampler.client = openai.OpenAI(
        api_key="not-a-real-key", base_url=server.url + "/v1", max_retries=0
    )
    return sampler


def samplers():
    """Each sampler branch and the settings it sends."""
    return [
        (ChatCompletionSampler(model="test"), ["model", "temperature", "max_tokens"]),
        (OChatCompletionSampler(model="test", reasoning_effort="low"), ["model", "reasoning_effort"]),
        (ResponsesSampler(model="test"), ["model", "temperature", "max_output_tokens"]),
        (
            ResponsesSampler(model="test", reasoning_model=True, reasoning_effort="low"),
            ["model", "reasoning", "reasoning.effort"],
        ),
    ]


def assert_stand_in(sampler, server, error_body):
    name = type(sampler).__name__
    raised, response = call(sampler, server, error_body)
    assert raised is None, (name, error_body, raised)
    assert response.response_text == STAND_INS[name], (name, response.response_text)
    assert response.response_metadata == {"usage": None}
    assert len(server.bodies) == 1


# A fake key for the clients, and no proxy, so requests reach the local server.
LOCAL_ENV = {"OPENAI_API_KEY": "not-a-real-key", "NO_PROXY": "*", "no_proxy": "*"}


@patch.dict(os.environ, LOCAL_ENV)
def test_a_setting_the_model_rejects_is_raised():
    # e.g. "Unsupported parameter: 'max_tokens' is not supported with this model."
    # fails the same way for every example, so it must not become a scored answer.
    # The Responses API sends such errors with "code": null.
    not_raised = []
    with BadRequestServer() as server:
        for sampler, params in samplers():
            local(sampler, server)
            codes = ["unsupported_parameter", "unsupported_value"]
            if isinstance(sampler, ResponsesSampler):
                codes.append(None)
            for param in params:
                for code in codes:
                    raised, _ = call(sampler, server, error(param, code))
                    if raised is None:
                        not_raised.append((type(sampler).__name__, param, code))
                    assert len(server.bodies) == 1
    assert not_raised == [], not_raised


@patch.dict(os.environ, LOCAL_ENV)
def test_the_settings_named_are_the_ones_sent():
    with BadRequestServer() as server:
        sent = []
        for sampler, params in samplers():
            call(local(sampler, server), server, error(None))
            body = server.bodies[0]
            sent.append(sorted(set(body) - {"messages", "input"}))
            if isinstance(sampler, ResponsesSampler) and sampler.reasoning_model:
                assert body["reasoning"] == {"effort": "low"}, body
            assert sent[-1] == sorted({p.split(".")[0] for p in params}), (sent[-1], params)


@patch.dict(os.environ, LOCAL_ENV)
def test_an_effort_left_unset_is_raised_like_one_that_was_set():
    # With no effort given, the reasoning branch still sends "reasoning": null with
    # every example, so a 400 naming reasoning.effort fails them all the same way.
    with BadRequestServer() as server:
        for effort, sent in [("low", {"effort": "low"}), (None, None)]:
            sampler = ResponsesSampler(
                model="test", reasoning_model=True, reasoning_effort=effort
            )
            local(sampler, server)
            for code in ["unsupported_value", None]:
                raised, _ = call(sampler, server, error("reasoning.effort", code))
                assert raised is not None, (effort, code)
                assert len(server.bodies) == 1
                assert server.bodies[0]["reasoning"] == sent, server.bodies[0]


@patch.dict(os.environ, LOCAL_ENV)
def test_a_bad_example_still_gets_a_stand_in_answer():
    # A 400 about one example's content keeps the existing behavior.
    with BadRequestServer() as server:
        for sampler, _ in samplers():
            local(sampler, server)
            for error_body in [
                error("absent"),
                error(None),
                error(None, code=None),
                error("messages"),
                error("input"),
                error("messages", code="context_length_exceeded"),
            ]:
                assert_stand_in(sampler, server, error_body)


@patch.dict(os.environ, LOCAL_ENV)
def test_a_setting_this_branch_did_not_send_gets_a_stand_in():
    # The reasoning branch of ResponsesSampler sends no temperature or
    # max_output_tokens, and ChatCompletionSampler sends no reasoning_effort.
    with BadRequestServer() as server:
        for sampler, params in [
            (ResponsesSampler(model="test", reasoning_model=True), ["temperature", "max_output_tokens"]),
            (ChatCompletionSampler(model="test"), ["reasoning_effort", "max_completion_tokens"]),
        ]:
            local(sampler, server)
            for param in params:
                for code in [UNSUPPORTED, None]:
                    assert_stand_in(sampler, server, error(param, code))


@patch.dict(os.environ, LOCAL_ENV)
def test_a_prompt_too_long_for_max_tokens_gets_a_stand_in():
    # vLLM names max_tokens when one prompt plus max_tokens is over the context
    # window, so a longer example can fail where a shorter one passes.
    vllm = {
        "code": 400,
        "message": "'max_tokens' or 'max_completion_tokens' is too large: 1024. This model's "
        "maximum context length is 4096 tokens and your request has 3500 input tokens "
        "(1024 > 4096 - 3500). (parameter=max_tokens, value=1024)",
        "param": "max_tokens",
        "type": "BadRequestError",
    }
    with BadRequestServer() as server:
        sampler = local(ChatCompletionSampler(model="test"), server)
        assert_stand_in(sampler, server, vllm)
        assert_stand_in(sampler, server, error("max_tokens", code="context_length_exceeded"))


if __name__ == "__main__":
    test_a_setting_the_model_rejects_is_raised()
    test_the_settings_named_are_the_ones_sent()
    test_an_effort_left_unset_is_raised_like_one_that_was_set()
    test_a_bad_example_still_gets_a_stand_in_answer()
    test_a_setting_this_branch_did_not_send_gets_a_stand_in()
    test_a_prompt_too_long_for_max_tokens_gets_a_stand_in()
