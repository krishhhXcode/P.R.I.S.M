"""Focused offline provider contract and fake-provider tests."""

import unittest

from prism.providers import FakeProvider, ProviderError, ProviderRequest, ProviderResponse, TokenUsage


class ProviderTests(unittest.TestCase):
    def setUp(self):
        self.request = ProviderRequest("fake", "test-model", "prompt text", {"temperature": 0.0})

    def test_success_preserves_raw_request_and_usage(self):
        usage = TokenUsage(input_tokens=3, output_tokens=2)
        provider = FakeProvider('raw text\n', usage=usage, latency_ms=12.5)
        result = provider.generate(self.request)
        self.assertEqual(result.status, "success")
        self.assertEqual(result.raw_response, 'raw text\n')
        self.assertEqual(result.request, self.request)
        self.assertEqual(result.request.settings, {"temperature": 0.0})
        self.assertEqual(result.usage, usage)
        self.assertEqual(result.latency_ms, 12.5)
        self.assertTrue(result.simulated)

    def test_missing_usage_is_not_invented(self):
        result = FakeProvider().generate(self.request)
        self.assertIsNone(result.usage)
        self.assertTrue(result.simulated)

    def test_error_preserves_raw_information(self):
        error = ProviderError("fake_error", "Simulated failure", raw_error="raw failure detail")
        result = FakeProvider("partial raw response", error=error).generate(self.request)
        self.assertEqual(result.status, "error")
        self.assertEqual(result.error, error)
        self.assertEqual(result.raw_response, "partial raw response")
        self.assertEqual(result.request, self.request)
        self.assertTrue(result.simulated)

    def test_error_can_have_no_response(self):
        error = ProviderError("fake_error", "Simulated failure", raw_error="connection lost")
        result = FakeProvider(raw_response=None, error=error).generate(self.request)
        self.assertEqual(result.status, "error")
        self.assertIsNone(result.raw_response)
        self.assertEqual(result.error, error)
        self.assertTrue(result.simulated)

    def test_fake_rejects_other_provider_identifier(self):
        request = ProviderRequest("another-provider", "model", "prompt")
        with self.assertRaises(ValueError):
            FakeProvider().generate(request)

    def test_success_without_response_is_rejected(self):
        with self.assertRaises(ValueError):
            FakeProvider(raw_response=None)
        with self.assertRaises(ValueError):
            ProviderResponse(self.request, "success", None, 0.0)

    def test_invalid_records_are_rejected(self):
        with self.assertRaises(ValueError):
            ProviderRequest(" ", "model", "prompt")
        with self.assertRaises(ValueError):
            ProviderRequest("fake", "model", "prompt", {"temperature": float("nan")})
        with self.assertRaises(ValueError):
            TokenUsage(input_tokens=-1)
        with self.assertRaises(ValueError):
            ProviderResponse(self.request, "error", None, 0.0)
        with self.assertRaises(ValueError):
            ProviderResponse(self.request, "success", "raw", -1.0)


if __name__ == "__main__":
    unittest.main()
