"""Validated provider records and an explicitly simulated offline provider."""

from dataclasses import dataclass, field
from math import isfinite
from types import MappingProxyType
from typing import Literal, Mapping, Protocol


SettingValue = str | int | float | bool | None


def _nonempty(value: object, name: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a nonempty string")


@dataclass(frozen=True)
class ProviderRequest:
    provider: str
    model: str
    prompt: str
    settings: Mapping[str, SettingValue] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for name in ("provider", "model", "prompt"):
            _nonempty(getattr(self, name), name)
        if not isinstance(self.settings, Mapping):
            raise ValueError("settings must be a mapping")
        for key, value in self.settings.items():
            _nonempty(key, "setting name")
            if value is not None and type(value) not in (str, int, float, bool):
                raise ValueError("settings values must be JSON scalars")
            if isinstance(value, float) and not isfinite(value):
                raise ValueError("settings values must be finite")
        object.__setattr__(self, "settings", MappingProxyType(dict(self.settings)))


@dataclass(frozen=True)
class TokenUsage:
    input_tokens: int | None = None
    output_tokens: int | None = None

    def __post_init__(self) -> None:
        for name in ("input_tokens", "output_tokens"):
            value = getattr(self, name)
            if value is not None and (type(value) is not int or value < 0):
                raise ValueError(f"{name} must be a nonnegative integer or None")


@dataclass(frozen=True)
class ProviderError:
    code: str
    message: str
    raw_error: str | None = None

    def __post_init__(self) -> None:
        _nonempty(self.code, "error code")
        _nonempty(self.message, "error message")
        if self.raw_error is not None and not isinstance(self.raw_error, str):
            raise ValueError("raw_error must be a string or None")


@dataclass(frozen=True)
class ProviderResponse:
    request: ProviderRequest
    status: Literal["success", "error"]
    raw_response: str | None
    latency_ms: float
    usage: TokenUsage | None = None
    error: ProviderError | None = None
    simulated: bool = False
    finish_reason: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.request, ProviderRequest):
            raise ValueError("request must be a ProviderRequest")
        if self.status not in ("success", "error"):
            raise ValueError("status must be success or error")
        if self.raw_response is not None and not isinstance(self.raw_response, str):
            raise ValueError("raw_response must be a string or None")
        if type(self.latency_ms) not in (int, float) or not isfinite(self.latency_ms) or self.latency_ms < 0:
            raise ValueError("latency_ms must be a finite nonnegative number")
        if self.usage is not None and not isinstance(self.usage, TokenUsage):
            raise ValueError("usage must be TokenUsage or None")
        if self.finish_reason is not None and (not isinstance(self.finish_reason, str) or not self.finish_reason.strip()):
            raise ValueError("finish_reason must be a nonempty string or None")
        if type(self.simulated) is not bool:
            raise ValueError("simulated must be a boolean")
        if self.status == "success":
            if self.raw_response is None or self.error is not None:
                raise ValueError("success requires a raw response and no error")
        elif not isinstance(self.error, ProviderError):
            raise ValueError("error status requires ProviderError")


class Provider(Protocol):
    def generate(self, request: ProviderRequest) -> ProviderResponse:
        """Return a validated response retaining the originating request."""
        ...


class FakeProvider:
    """Return configured simulated data; no network or real measurement occurs."""

    def __init__(self, raw_response: str | None = 'FAKE RESPONSE', *,
                 usage: TokenUsage | None = None,
                 error: ProviderError | None = None,
                 latency_ms: float = 0.0) -> None:
        if raw_response is not None and not isinstance(raw_response, str):
            raise ValueError("raw_response must be a string or None")
        if raw_response is None and error is None:
            raise ValueError("success requires a raw response")
        if usage is not None and not isinstance(usage, TokenUsage):
            raise ValueError("usage must be TokenUsage or None")
        if error is not None and not isinstance(error, ProviderError):
            raise ValueError("error must be ProviderError or None")
        if type(latency_ms) not in (int, float) or not isfinite(latency_ms) or latency_ms < 0:
            raise ValueError("latency_ms must be a finite nonnegative number")
        self.raw_response = raw_response
        self.usage = usage
        self.error = error
        self.latency_ms = latency_ms

    def generate(self, request: ProviderRequest) -> ProviderResponse:
        if not isinstance(request, ProviderRequest) or request.provider != "fake":
            raise ValueError("FakeProvider requires provider identifier fake")
        return ProviderResponse(
            request=request,
            status="error" if self.error is not None else "success",
            raw_response=self.raw_response,
            latency_ms=self.latency_ms,
            usage=self.usage,
            error=self.error,
            simulated=True,
        )
