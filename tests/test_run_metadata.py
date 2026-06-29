import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
sys.path.insert(0, str(SRC))


class RunMetadataTests(unittest.TestCase):
    def test_pipeline_writes_llm_run_metadata(self):
        from wiki_o.config import Settings
        from wiki_o.llm.fake import FakeLLMClient
        from wiki_o.pipeline import build_navigation_wiki

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source"
            output = root / "output"
            source.mkdir()
            (source / "syntax.md").write_text("# 模板语法\n\n使用 context.user.name。", encoding="utf-8")
            llm = FakeLLMClient({
                "suggested_type": "syntax",
                "summary": "模板语法说明。",
                "when_to_read": ["查询模板语法时阅读"],
                "keywords": ["context.user.name"],
                "error_patterns": [],
                "task_patterns": [],
                "confidence": "high",
                "needs_review": False,
            })

            build_navigation_wiki(source, output, settings=Settings(profile_mode="auto"), llm_client=llm)

            metadata = json.loads((output / "agent-index" / "run-metadata.json").read_text(encoding="utf-8"))

        self.assertEqual(metadata["requested_profile_mode"], "auto")
        self.assertEqual(metadata["profiler"], "llm")
        self.assertEqual(metadata["llm_calls"], 1)
        self.assertEqual(metadata["llm_failures"], 0)


if __name__ == "__main__":
    unittest.main()