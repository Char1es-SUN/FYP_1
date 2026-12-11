"""LLM clients: OpenAI-compatible HTTP client (stdlib only) + local mock for smoke tests."""

import json
import os
import random
import re
import time
import urllib.error
import urllib.request

from .tasks.countdown import solve


class BaseClient:
    name = "base"

    def __init__(self):
        self.usage = {"prompt_tokens": 0, "completion_tokens": 0, "reasoning_tokens": 0}

    def chat(self, messages, temperature=0.7, max_tokens=1024, meta=None):
        raise NotImplementedError

    def _account(self, pt, ct):
        self.usage["prompt_tokens"] += pt
        self.usage["completion_tokens"] += ct


class OpenAIChatClient(BaseClient):
    """Works with any OpenAI-compatible endpoint: DeepSeek, Qwen (DashScope), vLLM, etc."""

    name = "openai_compat"

    def __init__(self, base_url, api_key, model, timeout=120, extra=None):
        super().__init__()
        self.url = base_url.rstrip("/") + "/chat/completions"
        self.api_key = api_key
        self.model = model
        self.timeout = timeout
        self.extra = extra or {}

    def chat(self, messages, temperature=0.7, max_tokens=1024, meta=None):
        payload = {
            "model": self.model,
            "messages": messages,
            "max_tokens": max_tokens,
        }
        if temperature is not None:
            payload["temperature"] = temperature
        if self.extra:
            payload.update(self.extra)
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            self.url,
            data=data,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
        )
        last_err = None
        for attempt in range(6):
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    out = json.loads(resp.read().decode("utf-8"))
                text = (out.get("choices") or [{}])[0].get("message", {}).get("content") or ""
                usage = out.get("usage") or {}
                pt = int(usage.get("prompt_tokens") or 0)
                ct = int(usage.get("completion_tokens") or 0)
                rt = int((usage.get("completion_tokens_details") or {})
                         .get("reasoning_tokens") or 0)
                self._account(pt, ct)
                self.usage["reasoning_tokens"] += rt
                return text, {"prompt_tokens": pt, "completion_tokens": ct,
                              "reasoning_tokens": rt}
            except Exception as exc:  # noqa: BLE001 - transient network/API errors
                if isinstance(exc, urllib.error.HTTPError):
                    try:
                        body = exc.read().decode("utf-8", "replace")[:300]
                    except Exception:  # noqa: BLE001
                        body = ""
                    last_err = f"HTTP {exc.code}: {body}"
                    retryable = exc.code in (422, 429, 500, 502, 503, 504)
                else:
                    last_err = f"{type(exc).__name__}: {exc}"
                    retryable = True
                if not retryable:
                    break
                time.sleep(min(30, 3 * (2 ** attempt)))
        raise RuntimeError(f"LLM call failed after retries: {last_err}")


class MockClient(BaseClient):
    """Fake model for smoke tests: solves some episodes, fakes distillation JSON.

    Behaves like a weak, noisy solver so the whole pipeline (attempt -> verify ->
    distill -> memory -> consolidate -> eval) can be exercised without any API.
    """

    name = "mock"

    def __init__(self, seed=0, p_solve=0.3):
        super().__init__()
        self.rng = random.Random(seed)
        self.p_solve = p_solve

    def chat(self, messages, temperature=0.7, max_tokens=1024, meta=None):
        kind = (meta or {}).get("kind", "attempt")
        user = messages[-1]["content"]
        pt = max(1, len(user) // 4)
        if kind == "attempt":
            text = self._fake_attempt(user)
        elif kind == "distill_success":
            text = json.dumps({
                "type": "strategy",
                "text": "Try to build the target by multiplying two numbers first, "
                        "then adjust with the remaining numbers.",
            })
        elif kind == "distill_failure":
            text = json.dumps({
                "type": "pitfall",
                "text": "Do not use a number twice; before answering, check that the "
                        "expression uses exactly the given numbers and equals the target.",
            })
        else:
            text = json.dumps({
                "type": "strategy",
                "text": "Check the arithmetic of every intermediate step.",
            })
        ct = max(1, len(text) // 4)
        self._account(pt, ct)
        return text, {"prompt_tokens": pt, "completion_tokens": ct}

    def _fake_attempt(self, user):
        m = re.search(r"Numbers:\s*([\d,\s]+)", user)
        t = re.search(r"Target:\s*(\d+)", user)
        if not m or not t:
            return "Answer: 0"
        nums = [int(x) for x in re.findall(r"\d+", m.group(1))]
        target = int(t.group(1))
        if self.rng.random() < self.p_solve:
            expr = solve(nums, target)
            if expr:
                return f"Let me work through the numbers step by step.\nAnswer: {expr}"
        # Wrong but well-formed answer: hit a nearby target instead.
        for delta in (7, -5, 3):
            expr = solve(nums, target + delta)
            if expr:
                return f"I think this works.\nAnswer: {expr}"
        return "Answer: 0 + 0"


def make_client(cfg):
    llm_cfg = cfg.get("llm", {})
    provider = llm_cfg.get("provider", "openai_compat")
    if provider == "mock":
        return MockClient(seed=cfg.get("seed", 0),
                          p_solve=llm_cfg.get("mock_p_solve", 0.3))
    base_url_env = llm_cfg.get("base_url_env", "OPENAI_BASE_URL")
    api_key_env = llm_cfg.get("api_key_env", "OPENAI_API_KEY")
    base_url = os.environ.get(base_url_env, "")
    api_key = os.environ.get(api_key_env, "")
    if not base_url or not api_key:
        raise SystemExit(
            f"Missing environment variables: {base_url_env} / {api_key_env}. "
            "Export them first, or use the mock provider to smoke-test."
        )
    return OpenAIChatClient(
        base_url=base_url,
        api_key=api_key,
        model=llm_cfg["model"],
        timeout=llm_cfg.get("timeout", 120),
        extra=llm_cfg.get("extra"),
    )
