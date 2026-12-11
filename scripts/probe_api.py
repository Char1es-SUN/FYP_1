"""Probe an OpenAI-compatible endpoint: list models, optionally test one chat call.

Run this on your own machine (the sandbox cannot reach api.scnet.cn).

Usage:

    export OPENAI_API_KEY='sk-...'
    export OPENAI_BASE_URL='https://api.scnet.cn/api/llm/v1'
    python3 scripts/probe_api.py
    python3 scripts/probe_api.py --model <模型名>
"""

import argparse
import json
import os
import urllib.error
import urllib.request


def _request(url, key, payload=None, timeout=60):
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {key}",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8", "replace")
    except Exception as exc:  # noqa: BLE001 - report and keep going
        return None, f"{type(exc).__name__}: {exc}"


def main():
    ap = argparse.ArgumentParser(description="Probe an OpenAI-compatible endpoint.")
    ap.add_argument("--base-url", default=os.environ.get("OPENAI_BASE_URL", ""))
    ap.add_argument("--api-key", default=os.environ.get("OPENAI_API_KEY", ""))
    ap.add_argument("--model", default=None,
                    help="also send one chat completion to this model")
    args = ap.parse_args()
    base = args.base_url.rstrip("/")
    if not base or not args.api_key:
        raise SystemExit("set OPENAI_BASE_URL and OPENAI_API_KEY first")

    print(f"GET {base}/models")
    status, body = _request(base + "/models", args.api_key)
    print(f"status: {status}")
    try:
        data = json.loads(body)
        items = data.get("data") if isinstance(data, dict) else None
        if items:
            print("models:")
            for it in items:
                print(" -", it.get("id", it))
        else:
            print(body[:2000])
    except Exception:  # noqa: BLE001
        print(body[:2000])
    print()

    if args.model:
        print(f"POST {base}/chat/completions  model={args.model}")
        status, body = _request(base + "/chat/completions", args.api_key, {
            "model": args.model,
            "messages": [{"role": "user", "content": "用一句话回答：1+1等于几？"}],
            "max_tokens": 64,
            "temperature": 0,
        })
        print(f"status: {status}")
        try:
            data = json.loads(body)
            msg = (data.get("choices") or [{}])[0].get("message", {}).get("content")
            print("content:", msg)
            print("usage:", data.get("usage"))
        except Exception:  # noqa: BLE001
            print(body[:2000])


if __name__ == "__main__":
    main()
