from typing import Any

import openai

# The error `code` the Chat Completions API sends when a model does not take a
# setting at all, or not the value sent.
SETTING_ERROR_CODES = ("unsupported_parameter", "unsupported_value")


def rejects_a_setting(error: openai.BadRequestError, request: dict[str, Any]) -> bool:
    """True when a 400 says the model does not take a setting this request sent.

    Such a 400 fails every example the same way, so the caller should raise it
    rather than score a stand-in answer. Everything else returns False and keeps
    the stand-in: a 400 about the messages, one with no `param`, and a
    context-length error, even one that names `max_tokens` (vLLM reports a
    prompt plus max_tokens over the window that way, with code 400).

    The Responses API sends `code: null` for an unsupported setting, so a null
    code counts when `param` names a setting the request sent. A server that
    reports a per-example failure the same way would stop the run.
    """
    param = error.param
    if not isinstance(param, str):
        return False
    if error.code is not None and error.code not in SETTING_ERROR_CODES:
        return False
    sent = set(request) - {"messages", "input"}
    return param.split(".")[0] in sent  # "reasoning.effort" belongs to "reasoning"
