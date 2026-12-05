"""LLM gateway: the only module that talks to the Claude API.

- Strips emails and known member names from text before it is sent (QA-PR-01).
- Raises AIUnavailable on outages, rate limits or a missing key so callers can fall back
  to manual entry and basic rule checks (QA-AV-01).
- Records token usage on the AgentTask.
- Runs the tool-use loop for agents that need tools; tools are read-only by design.
"""
import json
import re
from typing import Callable

import anthropic

from .. import config
from ..models import AgentTask

BETAS = ["server-side-fallback-2026-07-01"]
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")


class AIUnavailable(Exception):
    """The Claude API can't be used right now (no key, outage, rate limit, refusal)."""


_client: anthropic.Anthropic | None = None


def client() -> anthropic.Anthropic:
    global _client
    if not config.ai_available():
        raise AIUnavailable("AI is turned off or no API key is set")
    if _client is None:
        _client = anthropic.Anthropic(max_retries=2, timeout=120)
    return _client


def scrub(text: str, names: list[str] | None = None) -> str:
    text = EMAIL_RE.sub("[email removed]", text)
    for n in names or []:
        if n and len(n) > 2:
            text = re.sub(re.escape(n), "[member]", text, flags=re.IGNORECASE)
    return text


def _call(task: AgentTask | None, model: str | None = None, **kwargs):
    model = model or config.AI_MODEL
    extra = {}
    # Server-side refusal fallbacks are only offered on the larger models; Haiku has none.
    if not model.startswith("claude-haiku"):
        extra = {"betas": BETAS, "fallbacks": "default"}
    try:
        resp = client().beta.messages.create(model=model, **extra, **kwargs)
    except anthropic.AuthenticationError as e:
        raise AIUnavailable(f"API key rejected: {e.message}") from e
    except anthropic.RateLimitError as e:
        raise AIUnavailable("Rate limited by the Claude API") from e
    except anthropic.APIConnectionError as e:
        raise AIUnavailable("Can't reach the Claude API") from e
    except anthropic.InternalServerError as e:
        raise AIUnavailable("Claude API error") from e
    except anthropic.APIStatusError as e:
        raise AIUnavailable(f"Claude API returned {e.status_code}: {e.message}") from e
    if task is not None and resp.usage is not None:
        task.input_tokens += resp.usage.input_tokens or 0
        task.output_tokens += resp.usage.output_tokens or 0
    if resp.stop_reason == "refusal":
        raise AIUnavailable("The model declined this request")
    return resp


def _final_json(resp) -> dict:
    texts = [b.text for b in resp.content if getattr(b, "type", "") == "text"]
    if not texts:
        raise AIUnavailable(f"No answer from the model (stop_reason={resp.stop_reason})")
    try:
        return json.loads(texts[-1])
    except json.JSONDecodeError as e:
        raise AIUnavailable("The model's answer was not valid JSON") from e


def structured(task: AgentTask | None, system: str, content, schema: dict, effort: str = "low",
               max_tokens: int = 8000, model: str | None = None) -> dict:
    """One call that must return JSON matching `schema`."""
    resp = _call(task, model=model, system=system, max_tokens=max_tokens,
                 output_config={"effort": effort, "format": {"type": "json_schema", "schema": schema}},
                 messages=[{"role": "user", "content": content}])
    return _final_json(resp)


def run_tools(task: AgentTask | None, system: str, content, tools: list[dict],
              handlers: dict[str, Callable[[dict], object]], schema: dict, effort: str = "medium",
              max_turns: int = 8, max_tokens: int = 16000, model: str | None = None,
              history: list[dict] | None = None) -> tuple[dict, list[dict]]:
    """Manual tool loop (we own the loop so every tool call is logged and read-only).
    `history` is earlier chat turns (alternating user/assistant, starting with user).
    Returns (final_json, tool_trace)."""
    messages = list(history or []) + [{"role": "user", "content": content}]
    trace: list[dict] = []
    for turn in range(max_turns):
        # on the last turn tools are switched off, so the model answers with what it has found so far
        last = {"tool_choice": {"type": "none"}} if turn == max_turns - 1 else {}
        # cache_control: each turn resends the previous one, so most of the request is read from the cache
        resp = _call(task, model=model, system=system, max_tokens=max_tokens, tools=tools, messages=messages,
                     output_config={"effort": effort, "format": {"type": "json_schema", "schema": schema}},
                     cache_control={"type": "ephemeral"}, **last)
        if resp.stop_reason == "pause_turn":
            messages.append({"role": "assistant", "content": resp.content})
            continue
        if resp.stop_reason != "tool_use":
            if resp.stop_reason == "max_tokens":
                raise AIUnavailable("The model ran out of output tokens")
            return _final_json(resp), trace
        messages.append({"role": "assistant", "content": resp.content})
        results = []
        for block in resp.content:
            if getattr(block, "type", "") != "tool_use":
                continue
            fn = handlers.get(block.name)
            try:
                out = fn(dict(block.input)) if fn else {"error": f"unknown tool {block.name}"}
                results.append({"type": "tool_result", "tool_use_id": block.id,
                                "content": json.dumps(out, default=str)})
            except Exception as e:  # tool errors go back to the model, not up the stack
                results.append({"type": "tool_result", "tool_use_id": block.id,
                                "content": f"Tool error: {e}", "is_error": True})
            trace.append({"tool": block.name, "input": dict(block.input)})
        messages.append({"role": "user", "content": results})
    raise AIUnavailable("The agent did not finish within the turn limit")
