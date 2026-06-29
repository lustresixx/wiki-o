import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
sys.path.insert(0, str(SRC))


class FacetedOutputTests(unittest.TestCase):
    def test_pipeline_writes_facet_indexes_and_shards(self):
        from wiki_o.pipeline import build_navigation_wiki

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source"
            output = root / "output"
            (source / "template").mkdir(parents=True)
            (source / "api").mkdir(parents=True)
            (source / "template" / "runtime.md").write_text(
                "# 模板运行时变量\n\n新版模板使用 `context.user.name`。\n\n## 常见报错\n\nVariable \"user\" is not defined",
                encoding="utf-8",
            )
            (source / "api" / "response.md").write_text(
                "# API 返回格式\n\n所有接口返回 `{code,message,data}`。",
                encoding="utf-8",
            )

            build_navigation_wiki(source, output)

            facets_path = output / "agent-index" / "facets.json"
            domain_path = output / "agent-index" / "domains" / "template.json"
            project_path = output / "agent-index" / "projects" / "common.json"
            markdown_path = output / "wiki" / "facets" / "index.md"

            self.assertTrue(facets_path.exists())
            self.assertTrue(domain_path.exists())
            self.assertTrue(project_path.exists())
            self.assertTrue(markdown_path.exists())

            facets = json.loads(facets_path.read_text(encoding="utf-8"))
            self.assertIn("template", facets["facets"]["domains"])
            self.assertIn("api", facets["facets"]["domains"])
            self.assertIn("common", facets["facets"]["projects"])
            self.assertIn("template-dsl", facets["facets"]["languages_or_dsls"])
            self.assertTrue(facets["routes"])

            domain = json.loads(domain_path.read_text(encoding="utf-8"))
            self.assertEqual(domain["domain"], "template")
            self.assertTrue(all(route["domain"] == "template" for route in domain["routes"]))

            project = json.loads(project_path.read_text(encoding="utf-8"))
            self.assertEqual(project["project"], "common")
            self.assertTrue(project["routes"])

            markdown = markdown_path.read_text(encoding="utf-8")
            self.assertIn("# 多维知识索引", markdown)
            self.assertIn("template", markdown)
            self.assertIn("common", markdown)


if __name__ == "__main__":
    unittest.main()
