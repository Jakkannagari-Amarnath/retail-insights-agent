"""Tiny LLM adapter. One function: ask(system, user) -> text.
Provider is chosen with LLM_PROVIDER (anthropic | gemini). Keys come from environment variables.
Keys are sent in headers (never in the URL). Busy servers (429/500/503) are retried, and if one
Gemini model is missing or stays busy, the next model in the list is tried."""
import os, sys, time, requests

DEFAULT_GEMINI = ["gemini-2.5-flash-lite", "gemini-2.5-flash", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]
RETRY_WAITS = [5, 15, 30]          # seconds to wait between attempts on one model
_working_model = None

def _post_with_retry(url, headers, payload):
    """Returns (response, None) on success, (None, reason) if this model should be skipped."""
    for attempt in range(len(RETRY_WAITS) + 1):
        r = requests.post(url, headers=headers, json=payload, timeout=120)
        if r.status_code == 200:
            return r, None
        if r.status_code == 404:
            return None, "not found"
        if r.status_code in (429, 500, 503) and attempt < len(RETRY_WAITS):
            wait = RETRY_WAITS[attempt]
            print(f"  [server busy ({r.status_code}), waiting {wait}s and trying again]", file=sys.stderr)
            time.sleep(wait)
            continue
        if r.status_code in (429, 500, 503):
            return None, f"busy ({r.status_code})"
        raise RuntimeError(f"HTTP {r.status_code}: {r.text[:400]}")
    return None, "busy"

def ask(system: str, user: str, max_tokens: int = 4096) -> str:
    global _working_model
    provider = os.getenv("LLM_PROVIDER", "anthropic").lower()
    if provider == "anthropic":
        r, why = _post_with_retry(
            "https://api.anthropic.com/v1/messages",
            {"x-api-key": os.environ["ANTHROPIC_API_KEY"], "anthropic-version": "2023-06-01", "content-type": "application/json"},
            {"model": os.getenv("ANTHROPIC_MODEL", "claude-haiku-4-5-20251001"), "max_tokens": max_tokens,
             "system": system, "messages": [{"role": "user", "content": user}]})
        if r is None:
            raise RuntimeError(f"Anthropic request failed: {why}")
        return r.json()["content"][0]["text"]
    if provider == "gemini":
        key = os.environ["GEMINI_API_KEY"]
        env = os.getenv("GEMINI_MODEL", "")
        models = [m.strip() for m in env.split(",") if m.strip()] or DEFAULT_GEMINI
        if _working_model:
            models = [_working_model] + [m for m in models if m != _working_model]
        headers = {"x-goog-api-key": key, "content-type": "application/json"}
        payload = {"system_instruction": {"parts": [{"text": system}]},
                   "contents": [{"role": "user", "parts": [{"text": user}]}],
                   "generationConfig": {"maxOutputTokens": max_tokens}}
        skipped = []
        for model in models:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            r, why = _post_with_retry(url, headers, payload)
            if r is not None:
                if model != _working_model:
                    print(f"[using Gemini model: {model}]", file=sys.stderr)
                _working_model = model
                cand = r.json()["candidates"][0]
                if cand.get("finishReason") == "MAX_TOKENS":
                    print("  [warning: the model reply was cut off at the token limit]", file=sys.stderr)
                return cand["content"]["parts"][0]["text"]
            skipped.append(f"{model}: {why}")
        raise RuntimeError("No Gemini model worked. Tried: " + "; ".join(skipped) +
                           ". Wait a few minutes, or set GEMINI_MODEL to a model name from aistudio.google.com.")
    raise ValueError(f"Unknown LLM_PROVIDER: {provider}")
