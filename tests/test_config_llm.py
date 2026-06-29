import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
sys.path.insert(0, str(SRC))


class ConfigAndLLMTests(unittest.TestCase):
    def test_load_settings_from_env_file_supports_deepseek_alias(self):
        from wiki_o.config import load_settings

        with tempfile.TemporaryDirectory() as tmp:
            env_path = Path(tmp) / ".env"
            env_path.write_text(
                "\n".join([
                    "WIKIO_LLM_PROVIDER=deepseek",
                    "WIKIO_LLM_BASE_URL=https://api.deepseek.com/v1",
                    "WIKIO_LLM_API_KEY=test-key",
                    "WIKIO_LLM_MODEL=deepseek-chat",
                    "WIKIO_LLM_JSON_MODE=true",
                    "WIKIO_DEFAULT_PROFILE_MODE=hybrid",
                ]),
                encoding="utf-8",
            )

            settings = load_settings(env_path=env_path)

        self.assertEqual(settings.llm.provider, "deepseek")
        self.assertEqual(settings.llm.base_url, "https://api.deepseek.com/v1")
        self.assertEqual(settings.llm.api_key, "test-key")
        self.assertEqual(settings.llm.model, "deepseek-chat")
        self.assertTrue(settings.llm.json_mode)
        self.assertEqual(settings.profile_mode, "hybrid")

    def test_load_settings_defaults_to_auto_profile_mode(self):
        from wiki_o.config import load_settings

        with tempfile.TemporaryDirectory() as tmp:
            env_path = Path(tmp) / ".env"
            env_path.write_text(
                "\n".join([
                    "WIKIO_LLM_BASE_URL=https://relay.example.com/v1",
                    "WIKIO_LLM_API_KEY=test-key",
                    "WIKIO_LLM_MODEL=deepseek-chat",
                ]),
                encoding="utf-8",
            )

            settings = load_settings(env_path=env_path)

        self.assertEqual(settings.profile_mode, "auto")

    def test_fake_llm_profiler_uses_structured_response(self):
        from wiki_o.llm.fake import FakeLLMClient
        from wiki_o.models import SourceDocument
        from wiki_o.profiler import LLMProfiler

        llm = FakeLLMClient({
            "suggested_type": "syntax",
            "summary": "Explains template context variables.",
            "when_to_read": ["Need to use context.user in templates"],
            "keywords": ["context.user", "{{ context.user.name }}"],
            "error_patterns": [],
            "task_patterns": [],
            "confidence": "high",
            "needs_review": False,
        })
        doc = SourceDocument(path="/repo/template.md", rel_path="template.md", title="Template", raw_text="Use context.user.")

        profile = LLMProfiler(llm).profile(doc)

        self.assertEqual(profile.suggested_type, "syntax")
        self.assertEqual(profile.confidence, "high")
        self.assertIn("context.user", profile.keywords)
        self.assertEqual(profile.source_path, "template.md")

    def test_openai_compatible_client_builds_chat_completion_request(self):
        from wiki_o.llm.openai_compatible import OpenAICompatibleClient

        captured = {}

        def transport(url, headers, payload, timeout):
            captured["url"] = url
            captured["headers"] = headers
            captured["payload"] = payload
            captured["timeout"] = timeout
            return {
                "choices": [
                    {"message": {"content": json.dumps({"suggested_type": "syntax", "summary": "ok"})}}
                ]
            }

        client = OpenAICompatibleClient(
            base_url="https://relay.example.com/v1",
            api_key="key",
            model="model-x",
            timeout_seconds=12,
            transport=transport,
        )

        result = client.complete_json("Classify this page")

        self.assertEqual(result["suggested_type"], "syntax")
        self.assertEqual(captured["url"], "https://relay.example.com/v1/chat/completions")
        self.assertEqual(captured["headers"]["Authorization"], "Bearer key")
        self.assertEqual(captured["payload"]["model"], "model-x")
        self.assertEqual(captured["payload"]["temperature"], 0)
        self.assertEqual(captured["timeout"], 12)


if __name__ == "__main__":
    unittest.main()
