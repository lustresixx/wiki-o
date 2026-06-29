import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
sys.path.insert(0, str(SRC))


class WikiOMVPTests(unittest.TestCase):
    def test_parse_markdown_extracts_title_links_code_and_sections(self):
        from wiki_o.markdown_parser import parse_markdown_file

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "doc.md"
            path.write_text(
                "# Template Runtime\n\nSee [Context](context.md).\n\n## Variables\n\n```handlebars\n{{ context.user.name }}\n```\n",
                encoding="utf-8",
            )

            doc = parse_markdown_file(path, root)

        self.assertEqual(doc.title, "Template Runtime")
        self.assertEqual([h.text for h in doc.headings], ["Template Runtime", "Variables"])
        self.assertEqual(doc.links[0].target, "context.md")
        self.assertEqual(doc.code_blocks[0].language, "handlebars")
        self.assertIn("context.user.name", doc.code_blocks[0].content)
        self.assertEqual(doc.rel_path, "doc.md")

    def test_profiler_classifies_error_and_extracts_keywords(self):
        from wiki_o.markdown_parser import parse_markdown_file
        from wiki_o.profiler import HeuristicProfiler

        fixture = ROOT / "tests" / "fixtures" / "sample_wiki" / "template-runtime.md"
        doc = parse_markdown_file(fixture, fixture.parent)
        profile = HeuristicProfiler().profile(doc)

        self.assertEqual(profile.suggested_type, "error")
        self.assertIn('Variable "user" is not defined', profile.error_patterns)
        self.assertIn("context.user", profile.keywords)
        self.assertFalse(profile.needs_review)

    def test_routes_map_profiles_to_agent_intents(self):
        from wiki_o.markdown_parser import parse_markdown_file
        from wiki_o.profiler import HeuristicProfiler
        from wiki_o.router import build_routes

        source = ROOT / "tests" / "fixtures" / "sample_wiki"
        profiles = [HeuristicProfiler().profile(parse_markdown_file(p, source)) for p in sorted(source.glob("*.md"))]
        routes = build_routes(profiles)
        by_target = {route.target: route for route in routes}

        self.assertEqual(by_target["template-runtime.md"].intent, "error_lookup")
        self.assertEqual(by_target["add-page.md"].intent, "workflow_lookup")
        self.assertIn("Template Runtime", by_target["template-runtime.md"].title)

    def test_pipeline_writes_navigation_outputs_without_modifying_sources(self):
        from wiki_o.pipeline import build_navigation_wiki

        source_fixture = ROOT / "tests" / "fixtures" / "sample_wiki"
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            source = tmp_root / "source"
            output = tmp_root / "output"
            shutil.copytree(source_fixture, source)
            before = {p.name: p.read_text(encoding="utf-8-sig") for p in source.glob("*.md")}

            build_navigation_wiki(source, output)

            after = {p.name: p.read_text(encoding="utf-8-sig") for p in source.glob("*.md")}
            self.assertEqual(before, after)
            self.assertTrue((output / "wiki" / "index.md").exists())
            self.assertTrue((output / "wiki" / "errors" / "index.md").exists())
            self.assertTrue((output / "wiki" / "workflows" / "index.md").exists())
            self.assertTrue((output / "agent-index" / "routes.json").exists())
            self.assertTrue((output / "agent-index" / "keywords.json").exists())
            self.assertTrue((output / "agent-index" / "source-map.json").exists())
            self.assertTrue((output / "reports" / "quality-report.md").exists())
            self.assertIn("Variable", (output / "wiki" / "index.md").read_text(encoding="utf-8"))
            routes = json.loads((output / "agent-index" / "routes.json").read_text(encoding="utf-8"))
            self.assertEqual(len(routes["routes"]), 2)

    def test_cli_build_command_generates_outputs(self):
        source_fixture = ROOT / "tests" / "fixtures" / "sample_wiki"
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "out"
            env = os.environ.copy()
            env["PYTHONPATH"] = str(SRC)
            result = subprocess.run(
                [sys.executable, "-m", "wiki_o.cli", "build", "--source", str(source_fixture), "--output", str(output)],
                cwd=str(ROOT),
                env=env,
                text=True,
                capture_output=True,
                check=False,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue((output / "wiki" / "index.md").exists())
            self.assertIn("Generated navigation wiki", result.stdout)


if __name__ == "__main__":
    unittest.main()
