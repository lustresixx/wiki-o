import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
sys.path.insert(0, str(SRC))


class LlmPriorityTests(unittest.TestCase):
    def test_llm_profile_does_not_merge_heuristic_error_noise(self):
        from wiki_o.llm.fake import FakeLLMClient
        from wiki_o.models import SourceDocument
        from wiki_o.profiler import LLMProfiler

        doc = SourceDocument(
            path="/repo/add-page.md",
            rel_path="add-page.md",
            title="新增页面流程",
            raw_text="新增页面流程。常见错误：如果忘记配置 scope，可能出现 Permission denied。",
        )
        llm = FakeLLMClient({
            "suggested_type": "workflow",
            "summary": "新增页面时需要创建组件、注册路由并补充菜单元数据。",
            "when_to_read": ["需要新增前端页面时阅读"],
            "keywords": ["新增页面", "注册路由", "菜单元数据"],
            "error_patterns": [],
            "task_patterns": ["新增页面"],
            "confidence": "high",
            "needs_review": False,
        })

        profile = LLMProfiler(llm).profile(doc)

        self.assertEqual(profile.suggested_type, "workflow")
        self.assertEqual(profile.error_patterns, [])
        self.assertNotIn("Permission denied", profile.keywords)
        self.assertEqual(profile.keywords, ["新增页面", "注册路由", "菜单元数据"])
        self.assertEqual(len(llm.prompts), 1)

    def test_pipeline_can_use_injected_llm_client_for_ai_judgment(self):
        from wiki_o.config import Settings
        from wiki_o.llm.fake import FakeLLMClient
        from wiki_o.pipeline import build_navigation_wiki

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            source = tmp_path / "source"
            output = tmp_path / "output"
            source.mkdir()
            (source / "add-page.md").write_text(
                "# 新增页面流程\n\n新增页面时注册路由。常见错误：Permission denied。",
                encoding="utf-8",
            )
            llm = FakeLLMClient({
                "suggested_type": "workflow",
                "summary": "新增页面流程。",
                "when_to_read": ["需要新增页面时阅读"],
                "keywords": ["新增页面", "注册路由"],
                "error_patterns": [],
                "task_patterns": ["新增页面"],
                "confidence": "high",
                "needs_review": False,
            })

            build_navigation_wiki(source, output, settings=Settings(profile_mode="hybrid"), llm_client=llm)

            routes = json.loads((output / "agent-index" / "routes.json").read_text(encoding="utf-8"))["routes"]

        self.assertEqual(routes[0]["intent"], "workflow_lookup")
        self.assertEqual(routes[0]["match"], ["新增页面", "注册路由"])
        self.assertEqual(len(llm.prompts), 1)


if __name__ == "__main__":
    unittest.main()

