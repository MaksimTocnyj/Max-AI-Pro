import unittest
from unittest.mock import patch

from app import config, engine, model_registry


class FakeResponse:
    status_code = 200

    def raise_for_status(self):
        return None


class FakeAsyncClient:
    def __init__(self, **kwargs):
        self.calls = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def post(self, url, headers=None, json=None):
        self.calls.append({"url": url, "headers": headers, "json": json})
        return FakeResponse()


class InferenceWarmupTests(unittest.IsolatedAsyncioTestCase):
    async def test_warmup_loads_default_ollama_model_and_keeps_it_alive(self):
        fake_client = FakeAsyncClient()
        with (
            patch.object(config, "MODEL_BASE_URL", "http://ollama:11434/v1"),
            patch.object(config, "MODEL_API_KEY", ""),
            patch.object(model_registry, "get_model", return_value={"model": "qwen2.5:0.5b"}),
            patch.object(engine.httpx, "AsyncClient", return_value=fake_client),
        ):
            result = await engine.warmup_model(retries=1)

        self.assertTrue(result)
        self.assertEqual(len(fake_client.calls), 1)
        call = fake_client.calls[0]
        self.assertEqual(call["url"], "http://ollama:11434/api/generate")
        self.assertEqual(call["json"]["model"], "qwen2.5:0.5b")
        self.assertEqual(call["json"]["keep_alive"], "24h")
        self.assertEqual(call["json"]["options"]["num_predict"], 1)

    async def test_warmup_falls_back_to_openai_compatible_endpoint(self):
        class FallbackClient(FakeAsyncClient):
            async def post(self, url, headers=None, json=None):
                self.calls.append({"url": url, "headers": headers, "json": json})
                if url.endswith("/api/generate"):
                    response = FakeResponse()
                    response.status_code = 404
                    return response
                return FakeResponse()

        fake_client = FallbackClient()
        with (
            patch.object(config, "MODEL_BASE_URL", "https://inference.example/v1"),
            patch.object(config, "MODEL_API_KEY", "test-key"),
            patch.object(model_registry, "get_model", return_value={"model": "test-model"}),
            patch.object(engine.httpx, "AsyncClient", return_value=fake_client),
        ):
            result = await engine.warmup_model(retries=1)

        self.assertTrue(result)
        self.assertEqual(fake_client.calls[0]["url"], "https://inference.example/api/generate")
        self.assertEqual(fake_client.calls[1]["url"], "https://inference.example/v1/chat/completions")
        self.assertEqual(fake_client.calls[1]["headers"]["Authorization"], "Bearer test-key")


if __name__ == "__main__":
    unittest.main()
