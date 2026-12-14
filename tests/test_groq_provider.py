"""Groq adapter tests: injected transport only, no network calls."""

import json
import unittest
from http.client import HTTPException, IncompleteRead
from unittest.mock import MagicMock, patch
from urllib.error import URLError

from prism.groq_provider import GroqProvider, URL, _http_transport
from prism.providers import ProviderRequest


class GroqProviderTests(unittest.TestCase):
    def setUp(self):
        self.request = ProviderRequest("groq", "configured-model", "prompt", {"temperature": 0.5, "max_completion_tokens": 20})
        self.key_patch = patch.dict("os.environ", {"GROQ_API_KEY": "mock-secret"})
        self.key_patch.start()
        self.addCleanup(self.key_patch.stop)

    def test_success_sends_model_prompt_and_settings_and_records_usage(self):
        calls = []
        def transport(url, body, key):
            calls.append((url, json.loads(body), key))
            return 200, json.dumps({"choices": [{"message": {"content": "raw answer"}}], "usage": {"prompt_tokens": 12, "completion_tokens": 5}})
        result = GroqProvider(transport=transport).generate(self.request)
        self.assertEqual(result.status, "success")
        self.assertEqual(result.raw_response, "raw answer")
        self.assertEqual((result.usage.input_tokens, result.usage.output_tokens), (12, 5))
        self.assertEqual(result.request, self.request)
        self.assertFalse(result.simulated)
        self.assertGreaterEqual(result.latency_ms, 0)
        self.assertEqual(calls[0][0], URL)
        self.assertEqual(calls[0][1], {"model": "configured-model", "messages": [{"role": "user", "content": "prompt"}], "temperature": 0.5, "max_completion_tokens": 20})
        self.assertEqual(len(calls), 1)

    def test_http_transport_sends_identification_and_header_only_credential(self):
        response = MagicMock()
        response.status = 200
        response.read.return_value = b"{}"
        opener = MagicMock()
        opener.open.return_value.__enter__.return_value = response
        body = b'{"model":"test"}'
        with patch("prism.groq_provider.build_opener", return_value=opener) as build:
            self.assertEqual(_http_transport(URL, body, "mock-secret"), (200, "{}"))
        request = opener.open.call_args.args[0]
        headers = {key.lower(): value for key, value in request.header_items()}
        self.assertEqual(headers["user-agent"], "PRISM-Research-Lab/1.0")
        self.assertEqual(headers["authorization"], "Bearer mock-secret")
        self.assertNotIn(b"mock-secret", request.data)
        self.assertNotIn("mock-secret", request.full_url)
        self.assertEqual([key for key, value in headers.items() if "mock-secret" in value], ["authorization"])
        self.assertEqual(opener.open.call_count, 1)
        handler = build.call_args.args[0]
        self.assertIsNone(handler.redirect_request(None, None, 302, "", {}, "https://example.invalid"))

    def test_cloudflare_1010_is_distinct_and_redacted(self):
        body = "<title>Access denied | Cloudflare</title><span>Error 1010</span> mock-secret"
        calls = []
        def transport(*args):
            calls.append(1)
            return 403, body
        result = GroqProvider(transport=transport).generate(self.request)
        self.assertEqual(result.error.code, "cloudflare_1010")
        self.assertNotIn("mock-secret", result.error.raw_error)
        self.assertIn("[REDACTED]", result.error.raw_error)
        self.assertEqual(len(calls), 1)
        generic = GroqProvider(transport=lambda *_: (403, "Cloudflare denied request")).generate(self.request)
        self.assertEqual(generic.error.code, "authentication")

    def test_missing_usage_remains_missing(self):
        provider = GroqProvider(transport=lambda *_: (200, '{"choices":[{"message":{"content":"ok"}}]}'))
        self.assertIsNone(provider.generate(self.request).usage)

    def test_http_errors_are_classified_and_key_redacted(self):
        for status, code in ((401, "authentication"), (403, "authentication"), (429, "rate_limit"), (500, "http_error")):
            with self.subTest(status=status):
                result = GroqProvider(transport=lambda *_, s=status: (s, '{"error":"mock-secret"}')).generate(self.request)
                self.assertEqual(result.error.code, code)
                self.assertNotIn("mock-secret", result.error.raw_error)
                self.assertIn("[REDACTED]", result.error.raw_error)
                self.assertIsNone(result.raw_response)

    def test_network_error_preserves_redacted_detail_without_retry(self):
        calls = []
        def transport(*args):
            calls.append(1)
            raise URLError("offline mock-secret")
        result = GroqProvider(transport=transport).generate(self.request)
        self.assertEqual(result.error.code, "network_error")
        self.assertNotIn("mock-secret", result.error.raw_error)
        self.assertEqual(len(calls), 1)

    def test_http_exceptions_return_redacted_network_error_without_retry(self):
        for exception in (IncompleteRead(b"partial", 10), HTTPException("mock-secret")):
            with self.subTest(exception=type(exception).__name__):
                calls = []
                def transport(*args):
                    calls.append(1)
                    raise exception
                result = GroqProvider(transport=transport).generate(self.request)
                self.assertEqual(result.status, "error")
                self.assertEqual(result.error.code, "network_error")
                self.assertNotIn("mock-secret", result.error.raw_error)
                self.assertEqual(len(calls), 1)

    def test_malformed_response_and_usage(self):
        for body in ('not json', '{"choices":[]}', '{"choices":[{"message":{"content":"ok"}}],"usage":{"prompt_tokens":-1}}'):
            with self.subTest(body=body):
                result = GroqProvider(transport=lambda *_, b=body: (200, b)).generate(self.request)
                self.assertEqual(result.error.code, "malformed_response")
                self.assertEqual(result.error.raw_error, body)

    def test_missing_key_and_invalid_configuration_do_not_call_transport(self):
        def forbidden(*args):
            self.fail("transport must not be called")
        provider = GroqProvider(transport=forbidden)
        with patch.dict("os.environ", {"GROQ_API_KEY": ""}):
            self.assertEqual(provider.generate(self.request).error.code, "authentication")
        with self.assertRaises(ValueError):
            provider.generate(ProviderRequest("fake", "model", "prompt"))
        with self.assertRaises(ValueError):
            provider.generate(ProviderRequest("groq", "model", "prompt", {"stream": True}))


if __name__ == "__main__":
    unittest.main()
