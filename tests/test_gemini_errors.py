"""Gemini SDK errors are mapped to the right ProviderError subclasses."""
import asyncio

import pytest
from google.genai import errors

from ai_provider import ProviderAuthError, ProviderRateLimitError, ProviderUnavailableError
from gemini_provider import GeminiProvider

# What the Gemini API returns for a rejected key (captured from a real call).
INVALID_KEY = {
    "error": {
        "code": 400,
        "message": "API key not valid. Please pass a valid API key.",
        "status": "INVALID_ARGUMENT",
        "details": [
            {
                "@type": "type.googleapis.com/google.rpc.ErrorInfo",
                "reason": "API_KEY_INVALID",
                "domain": "googleapis.com",
            }
        ],
    }
}


def _provider_raising(exc):
    provider = GeminiProvider(api_key="dummy", model="gemini-test")

    class _Models:
        def generate_content(self, **kwargs):
            raise exc

    class _Client:  # stands in for genai.Client, whose `models` is read-only
        models = _Models()

    provider._client = _Client()
    return provider


def _call(provider):
    return asyncio.run(provider.generate_text(system_prompt="s", user_prompt="u", max_tokens=5))


def test_invalid_api_key_is_an_auth_error_not_retried():
    with pytest.raises(ProviderAuthError) as info:
        _call(_provider_raising(errors.ClientError(400, INVALID_KEY)))
    assert info.value.retriable is False


def test_other_bad_requests_stay_unavailable():
    other = {"error": {"code": 400, "message": "Invalid model name.", "status": "INVALID_ARGUMENT"}}
    with pytest.raises(ProviderUnavailableError):
        _call(_provider_raising(errors.ClientError(400, other)))


@pytest.mark.parametrize("code", [401, 403])
def test_unauthorized_and_forbidden_are_auth_errors(code):
    with pytest.raises(ProviderAuthError):
        _call(_provider_raising(errors.ClientError(code, {"error": {"code": code, "message": "denied"}})))


def test_rate_limit_is_mapped():
    with pytest.raises(ProviderRateLimitError):
        _call(_provider_raising(errors.ClientError(429, {"error": {"code": 429, "message": "quota"}})))
