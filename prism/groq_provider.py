"""Groq chat-completions adapter; model access and billing require verification."""

import json
import os
import re
import time
from collections.abc import Callable
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from prism.providers import ProviderError, ProviderRequest, ProviderResponse, TokenUsage

URL = "https://api.groq.com/openai/v1/chat/completions"
ALLOWED_SETTINGS = {"temperature", "top_p", "max_completion_tokens", "seed"}
Transport = Callable[[str, bytes, str], tuple[int, str]]


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _http_transport(url: str, body: bytes, api_key: str) -> tuple[int, str]:
    request = Request(url, data=body, method="POST", headers={
        "Authorization": f"Bearer {api_key}", "Content-Type": "application/json",
        "User-Agent": "PRISM-Research-Lab/1.0",
    })
    opener = build_opener(_NoRedirect())
    try:
        with opener.open(request, timeout=30) as response:
            return response.status, response.read().decode("utf-8", errors="replace")
    except HTTPError as exc:
        return exc.code, exc.read().decode("utf-8", errors="replace")


def _safe(text: str, api_key: str) -> str:
    return text.replace(api_key, "[REDACTED]") if api_key else text


class GroqProvider:
    """Adapter for Groq's non-streaming chat-completions API; no retries."""

    def __init__(self, *, transport: Transport | None = None):
        self._transport = transport if transport is not None else _http_transport

    def generate(self, request: ProviderRequest) -> ProviderResponse:
        if not isinstance(request, ProviderRequest) or request.provider != "groq":
            raise ValueError("GroqProvider requires provider identifier groq")
        unsupported = set(request.settings) - ALLOWED_SETTINGS
        if unsupported:
            raise ValueError(f"Unsupported Groq settings: {', '.join(sorted(unsupported))}")
        for name, value in request.settings.items():
            if name in ("temperature", "top_p"):
                if type(value) not in (int, float) or not 0 <= value <= (2 if name == "temperature" else 1):
                    raise ValueError(f"Invalid {name}")
            elif type(value) is not int or (name == "max_completion_tokens" and value < 1):
                raise ValueError(f"Invalid {name}")
        key = os.environ.get("GROQ_API_KEY", "").strip()
        if not key:
            return ProviderResponse(request, "error", None, 0.0, error=ProviderError(
                "authentication", "GROQ_API_KEY is not set."))
        payload = {"model": request.model, "messages": [{"role": "user", "content": request.prompt}], **request.settings}
        body = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8")
        start = time.monotonic()
        try:
            status, raw = self._transport(URL, body, key)
        except (URLError, TimeoutError, OSError, HTTPException) as exc:
            latency = (time.monotonic() - start) * 1000
            detail = _safe(str(exc), key)
            return ProviderResponse(request, "error", None, latency, error=ProviderError(
                "network_error", "Groq request failed due to a network error.", raw_error=detail))
        latency = (time.monotonic() - start) * 1000
        safe_raw = _safe(raw, key)
        if not 200 <= status < 300:
            cloudflare_1010 = (status == 403 and "cloudflare" in raw.lower()
                               and re.search(r"\berror\s*(?:code\s*:?\s*)?1010\b", raw, re.IGNORECASE))
            if cloudflare_1010:
                code = "cloudflare_1010"
            else:
                code = "authentication" if status in (401, 403) else "rate_limit" if status == 429 else "http_error"
            return ProviderResponse(request, "error", None, latency, error=ProviderError(
                code, f"Groq returned HTTP {status}.", raw_error=safe_raw))
        usage = None
        finish_reason = None
        try:
            data = json.loads(raw)
            choice = data["choices"][0]
            reported_finish = choice.get("finish_reason")
            finish_reason = _safe(reported_finish, key) if isinstance(reported_finish, str) and reported_finish.strip() else None
            raw_usage = data.get("usage")
            if raw_usage is None:
                usage = None
            elif isinstance(raw_usage, dict):
                usage = TokenUsage(input_tokens=raw_usage.get("prompt_tokens"),
                                   output_tokens=raw_usage.get("completion_tokens"))
            else:
                raise ValueError("usage is not an object")
            text = choice["message"]["content"]
        except (ValueError, TypeError, KeyError, IndexError, AttributeError):
            return ProviderResponse(request, "error", None, latency, usage=usage, finish_reason=finish_reason,
                error=ProviderError("malformed_response", "Groq returned an invalid chat-completion response.", raw_error=safe_raw))
        if not isinstance(text, str):
            return ProviderResponse(request, "error", None, latency, usage=usage, finish_reason=finish_reason,
                error=ProviderError("missing_content", "Groq returned missing or non-text message content.", raw_error=safe_raw))
        return ProviderResponse(request, "success", _safe(text, key), latency, usage=usage, finish_reason=finish_reason)
