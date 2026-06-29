import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
sys.path.insert(0, str(SRC))


class AgentIndexTests(unittest.TestCase):
    def test_pipeline_writes_error_and_task_indexes(self):
        from wiki_o.pipeline import build_navigation_wiki

        source_fixture = ROOT / "tests" / "fixtures" / "sample_wiki"
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            source = tmp_root / "source"
            output = tmp_root / "output"
            shutil.copytree(source_fixture, source)

            build_navigation_wiki(source, output)

            errors = json.loads((output / "agent-index" / "errors.json").read_text(encoding="utf-8"))
            tasks = json.loads((output / "agent-index" / "tasks.json").read_text(encoding="utf-8"))

        self.assertEqual(errors["errors"][0]["target"], "template-runtime.md")
        self.assertIn('Variable "user" is not defined', errors["errors"][0]["match"])
        self.assertEqual(tasks["tasks"][0]["target"], "add-page.md")
        self.assertIn("Add Page Workflow", tasks["tasks"][0]["match"])


if __name__ == "__main__":
    unittest.main()
