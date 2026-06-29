import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
sys.path.insert(0, str(SRC))


class FacetedRouteTests(unittest.TestCase):
    def test_route_json_serializes_facet_fields(self):
        from wiki_o.models import RouteEntry
        from wiki_o.renderers import render_routes_json

        route = RouteEntry(
            intent="error_lookup",
            match=["user is not defined"],
            target="template/runtime-variables.md",
            title="模板运行时变量",
            summary="说明模板变量作用域。",
            confidence="high",
            needs_review=False,
            source=["template/runtime-variables.md"],
            project_scope=["common", "platform-admin"],
            domain="template",
            knowledge_type="error",
            language_or_dsl="template-dsl",
            scenario=["template-rendering"],
            route_terms=["user is not defined"],
            evidence=["模板变量不再注入顶层作用域"],
        )

        payload = json.loads(render_routes_json([route]))
        serialized = payload["routes"][0]

        self.assertEqual(serialized["project_scope"], ["common", "platform-admin"])
        self.assertEqual(serialized["domain"], "template")
        self.assertEqual(serialized["knowledge_type"], "error")
        self.assertEqual(serialized["language_or_dsl"], "template-dsl")
        self.assertEqual(serialized["scenario"], ["template-rendering"])
        self.assertEqual(serialized["route_terms"], ["user is not defined"])
        self.assertEqual(serialized["evidence"], ["模板变量不再注入顶层作用域"])

    def test_heuristic_profile_populates_basic_facets(self):
        from wiki_o.markdown_parser import parse_markdown_file
        from wiki_o.profiler import HeuristicProfiler

        fixture = ROOT / "tests" / "fixtures" / "sample_wiki" / "template-runtime.md"
        profile = HeuristicProfiler().profile(parse_markdown_file(fixture, fixture.parent))

        self.assertEqual(profile.project_scope, ["common"])
        self.assertEqual(profile.domain, "template")
        self.assertEqual(profile.knowledge_type, "error")
        self.assertEqual(profile.language_or_dsl, "template-dsl")
        self.assertIn("Template Runtime", profile.scenario)
        self.assertTrue(profile.route_terms)
        self.assertTrue(profile.evidence)

    def test_llm_profile_preserves_returned_facets(self):
        from wiki_o.llm.fake import FakeLLMClient
        from wiki_o.models import SourceDocument
        from wiki_o.profiler import LLMProfiler

        llm = FakeLLMClient({
            "suggested_type": "error",
            "summary": "模板变量作用域错误。",
            "when_to_read": ["模板变量未定义时阅读"],
            "keywords": ["context.user"],
            "error_patterns": ["Variable \"user\" is not defined"],
            "task_patterns": [],
            "project_scope": ["common", "platform-admin"],
            "domain": "template",
            "knowledge_type": "error",
            "language_or_dsl": "template-dsl",
            "scenario": ["template-rendering", "variable-access"],
            "route_terms": ["user is not defined", "context.user"],
            "evidence": ["模板变量不再全部注入到顶层作用域"],
            "confidence": "high",
            "needs_review": False,
        })
        doc = SourceDocument(
            path="/repo/template/runtime.md",
            rel_path="template/runtime.md",
            title="模板运行时变量",
            raw_text="新版页面运行时中，模板变量不再全部注入到顶层作用域。",
        )

        profile = LLMProfiler(llm).profile(doc)

        self.assertEqual(profile.project_scope, ["common", "platform-admin"])
        self.assertEqual(profile.domain, "template")
        self.assertEqual(profile.knowledge_type, "error")
        self.assertEqual(profile.language_or_dsl, "template-dsl")
        self.assertEqual(profile.scenario, ["template-rendering", "variable-access"])
        self.assertEqual(profile.route_terms, ["user is not defined", "context.user"])
        self.assertEqual(profile.evidence, ["模板变量不再全部注入到顶层作用域"])

    def test_build_routes_copies_facets_and_prefers_route_terms(self):
        from wiki_o.models import PageProfile
        from wiki_o.router import build_routes

        profile = PageProfile(
            source_path="template/runtime.md",
            suggested_type="error",
            title="模板运行时变量",
            summary="模板变量作用域。",
            keywords=["context.user"],
            error_patterns=["Variable \"user\" is not defined"],
            confidence="high",
            needs_review=False,
            project_scope=["common", "platform-admin"],
            domain="template",
            knowledge_type="error",
            language_or_dsl="template-dsl",
            scenario=["template-rendering"],
            route_terms=["user is not defined"],
            evidence=["模板变量不再注入顶层作用域"],
        )

        route = build_routes([profile])[0]

        self.assertEqual(route.match[0], "user is not defined")
        self.assertEqual(route.project_scope, ["common", "platform-admin"])
        self.assertEqual(route.domain, "template")
        self.assertEqual(route.knowledge_type, "error")
        self.assertEqual(route.language_or_dsl, "template-dsl")
        self.assertEqual(route.scenario, ["template-rendering"])
        self.assertEqual(route.route_terms, ["user is not defined"])
        self.assertEqual(route.evidence, ["模板变量不再注入顶层作用域"])



    def test_heuristic_domain_prefers_path_and_title_over_incidental_error_examples(self):
        from wiki_o.models import SourceDocument
        from wiki_o.profiler import HeuristicProfiler

        api_doc = SourceDocument(
            path="/repo/api/response-format.md",
            rel_path="api/response-format.md",
            title="API 返回格式",
            raw_text='错误格式示例：{"code":403,"message":"Permission denied"}',
        )
        frontend_doc = SourceDocument(
            path="/repo/frontend/add-page.md",
            rel_path="frontend/add-page.md",
            title="新增页面流程",
            raw_text="如果忘记配置 scope，可能出现 Permission denied。",
        )
        runtime_doc = SourceDocument(
            path="/repo/runtime/context-object.md",
            rel_path="runtime/context-object.md",
            title="运行时上下文说明",
            raw_text="示例：{{ context.user.name }}",
        )

        profiler = HeuristicProfiler()

        self.assertEqual(profiler.profile(api_doc).domain, "api")
        self.assertEqual(profiler.profile(frontend_doc).domain, "frontend")
        self.assertEqual(profiler.profile(runtime_doc).domain, "runtime")

if __name__ == "__main__":
    unittest.main()