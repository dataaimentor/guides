"""Unit tests for the zero-cost multi-provider LLM router."""
import json
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import llm_router  # noqa: E402


class RouterTest(unittest.TestCase):
    def setUp(self):
        llm_router.reset_state_for_tests()

    def test_openrouter_discovery_accepts_only_free_open_text_models(self):
        response = {"data": [
            {"id": "google/gemma-4-26b-a4b-it:free",
             "pricing": {"prompt": "0", "completion": "0"},
             "architecture": {"input_modalities": ["text"], "output_modalities": ["text"]}},
            {"id": "google/gemma-4-paid",
             "pricing": {"prompt": "0.1", "completion": "0.2"},
             "architecture": {"input_modalities": ["text"], "output_modalities": ["text"]}},
            {"id": "meta-llama/closed-model:free",
             "pricing": {"prompt": "0", "completion": "0"},
             "architecture": {"input_modalities": ["text"], "output_modalities": ["text"]}},
            {"id": "nvidia/nemotron-3.5-lightning:free",
             "pricing": {"prompt": "0", "completion": "0"},
             "architecture": {"input_modalities": ["text"], "output_modalities": ["text"]}},
            {"id": "recursive/flint-v1.0:free",
             "pricing": {"prompt": "0", "completion": "0"},
             "architecture": {"input_modalities": ["text"], "output_modalities": ["text"]}},
            {"id": "nvidia/nemotron-3-ultra-550b-a55b:free",
             "pricing": {"prompt": "0", "completion": "0"},
             "architecture": {"input_modalities": ["text"], "output_modalities": ["text"]}},
            {"id": "nvidia/embed-model:free",
             "pricing": {"prompt": "0", "completion": "0"},
             "architecture": {"input_modalities": ["text"], "output_modalities": ["embedding"]}},
        ]}
        with mock.patch.object(llm_router, "_json_request", return_value=response):
            models = llm_router.discover_openrouter_free_models("key")
        self.assertEqual(models, [
            "nvidia/nemotron-3-ultra-550b-a55b:free",
            "nvidia/nemotron-3.5-lightning:free",
            "google/gemma-4-26b-a4b-it:free",
            "recursive/flint-v1.0:free",
        ])

    def test_providers_require_free_tier_acknowledgements(self):
        env = {
            "GROQ_API_KEY": "g", "GROQ_FREE_TIER_ACK": "true",
            "OPENROUTER_API_KEY": "o",
            "CLOUDFLARE_API_TOKEN": "c", "CLOUDFLARE_ACCOUNT_ID": "id",
            "CLOUDFLARE_FREE_TIER_ACK": "true",
        }
        with mock.patch.dict(os.environ, env, clear=True), \
             mock.patch.object(llm_router, "discover_groq_open_models",
                               return_value=list(llm_router.GROQ_MODELS)), \
             mock.patch.object(llm_router, "discover_openrouter_free_models",
                               return_value=["google/gemma-4-26b-a4b-it:free"]):
            providers = llm_router.configured_providers()
        self.assertEqual([p.name for p in providers], ["groq", "openrouter", "cloudflare"])
        self.assertGreaterEqual(len(providers[0].models), 3)
        self.assertGreaterEqual(len(providers[2].models), 4)

    def test_provider_payload_uses_correct_completion_limit_field(self):
        provider = llm_router.Provider(
            "groq", "https://groq.test", "g", ("openai/gpt-oss-120b",),
            {"Authorization": "Bearer g"},
        )
        captured = {}
        def fake_request(url, headers, body, timeout=0):
            captured.update(json.loads(body))
            return {"choices": [{"message": {"content": '{"ok": true}'}}]}
        with mock.patch.object(llm_router, "_json_request", side_effect=fake_request):
            result = llm_router._call(provider, "openai/gpt-oss-120b", "prompt", 0.2, 1234)
        self.assertEqual(result, '{"ok": true}')
        self.assertEqual(captured["max_completion_tokens"], 1234)
        self.assertNotIn("max_tokens", captured)

    def test_optional_ollama_pool_has_four_local_models(self):
        with mock.patch.dict(os.environ, {
            "OLLAMA_BASE_URL": "http://localhost:11434/v1",
            "OLLAMA_MODELS": "",
            "GROQ_API_KEY": "",
            "OPENROUTER_API_KEY": "",
            "CLOUDFLARE_API_TOKEN": "",
        }, clear=True):
            providers = llm_router.configured_providers()
        self.assertEqual(providers[0].name, "ollama")
        self.assertEqual(len(providers[0].models), 4)
        self.assertEqual(
            providers[0].endpoint,
            "http://localhost:11434/v1/chat/completions",
        )

    def test_router_fails_over_to_next_provider(self):
        providers = [
            llm_router.Provider("groq", "https://groq.test", "g",
                                ("openai/gpt-oss-120b", "openai/gpt-oss-20b"),
                                {"Authorization": "Bearer g"}),
            llm_router.Provider("cloudflare", "https://cf.test", "c",
                                ("@cf/openai/gpt-oss-120b",),
                                {"Authorization": "Bearer c"}),
        ]
        with mock.patch.object(llm_router, "configured_providers", return_value=providers), \
             mock.patch.object(llm_router, "_call", side_effect=[
                 llm_router.ProviderFailure("groq", "openai/gpt-oss-120b", "429", True),
                 '{"ok": true}',
             ]):
            self.assertEqual(llm_router.generate_json("prompt"), {"ok": True})

    def test_router_rotates_models_after_success(self):
        provider = llm_router.Provider(
            "groq", "https://groq.test", "g",
            ("openai/gpt-oss-120b", "openai/gpt-oss-20b", "qwen/qwen3.8-27b"),
            {"Authorization": "Bearer g"},
        )
        seen = []
        def fake_call(provider, model, prompt, temperature, max_tokens):
            seen.append(model)
            return '{"ok": true}'
        with mock.patch.object(llm_router, "configured_providers", return_value=[provider]), \
             mock.patch.object(llm_router, "_call", side_effect=fake_call):
            llm_router.generate_json("one")
            llm_router.generate_json("two")
        self.assertEqual(seen, ["openai/gpt-oss-120b", "openai/gpt-oss-20b"])

    def test_router_round_robins_across_providers(self):
        providers = [
            llm_router.Provider("groq", "https://groq.test", "g", ("g1", "g2", "g3"),
                                {"Authorization": "Bearer g"}),
            llm_router.Provider("openrouter", "https://or.test", "o", ("o1", "o2", "o3", "o4"),
                                {"Authorization": "Bearer o"}),
            llm_router.Provider("cloudflare", "https://cf.test", "c", ("c1", "c2", "c3", "c4"),
                                {"Authorization": "Bearer c"}),
        ]
        seen = []
        def fake_call(provider, model, prompt, temperature, max_tokens):
            seen.append(provider.name)
            return '{"provider": "' + provider.name + '"}'
        with mock.patch.object(llm_router, "configured_providers", return_value=providers), \
             mock.patch.object(llm_router, "_call", side_effect=fake_call):
            self.assertEqual(llm_router.generate_json("1")["provider"], "groq")
            self.assertEqual(llm_router.generate_json("2")["provider"], "openrouter")
            self.assertEqual(llm_router.generate_json("3")["provider"], "cloudflare")
        self.assertEqual(seen, ["groq", "openrouter", "cloudflare"])

    def test_router_advances_to_remaining_models_after_failures(self):
        provider = llm_router.Provider(
            "groq", "https://groq.test", "g",
            ("openai/gpt-oss-120b", "openai/gpt-oss-20b", "qwen/qwen3.8-27b"),
            {"Authorization": "Bearer g"},
        )
        seen = []
        def fake_call(provider, model, prompt, temperature, max_tokens):
            seen.append(model)
            if model != "qwen/qwen3.8-27b":
                raise llm_router.ProviderFailure(provider.name, model, "model unavailable")
            return '{"ok": true}'
        with mock.patch.object(llm_router, "configured_providers", return_value=[provider]), \
             mock.patch.object(llm_router, "_call", side_effect=fake_call):
            with self.assertRaises(llm_router.NoFreeProviderAvailable):
                llm_router.generate_json("first")
            self.assertEqual(llm_router.generate_json("second"), {"ok": True})
        self.assertEqual(seen, [
            "openai/gpt-oss-120b",
            "openai/gpt-oss-20b",
            "qwen/qwen3.8-27b",
        ])

    def test_no_configured_provider_is_an_explicit_failure(self):
        with mock.patch.object(llm_router, "configured_providers", return_value=[]):
            with self.assertRaises(llm_router.NoFreeProviderAvailable):
                llm_router.generate_json("prompt")


if __name__ == "__main__":
    unittest.main()
