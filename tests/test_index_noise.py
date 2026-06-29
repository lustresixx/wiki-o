import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
sys.path.insert(0, str(SRC))


class IndexNoiseTests(unittest.TestCase):
    def test_non_error_profile_drops_incidental_error_terms(self):
        from wiki_o.models import SourceDocument
        from wiki_o.profiler import HeuristicProfiler
        from wiki_o.router import build_routes

        doc = SourceDocument(
            path="/repo/add-page.md",
            rel_path="add-page.md",
            title="新增页面流程",
            raw_text="新增页面时注册路由。如果忘记配置 scope，可能出现 Permission denied。",
        )

        profile = HeuristicProfiler().profile(doc)
        route = build_routes([profile])[0]

        self.assertEqual(profile.suggested_type, "workflow")
        self.assertEqual(profile.error_patterns, [])
        self.assertNotIn("Permission denied", profile.keywords)
        self.assertNotIn("Permission denied", route.match)

    def test_multiline_code_blocks_are_not_indexed_as_whole_keywords(self):
        from wiki_o.heuristics import extract_keywords
        from wiki_o.models import CodeBlock, SourceDocument

        code = '{\n  "code": 403,\n  "message": "Permission denied",\n  "data": null\n}'
        doc = SourceDocument(
            path="/repo/response-format.md",
            rel_path="response-format.md",
            title="API 返回格式",
            raw_text=f"# API 返回格式\n\n```json\n{code}\n```",
            code_blocks=[CodeBlock(language="json", content=code)],
        )

        keywords = extract_keywords(doc, include_errors=False)

        self.assertNotIn(code, keywords)
        self.assertNotIn("Permission denied", keywords)

    def test_json_literals_and_markdown_links_are_not_query_terms(self):
        from wiki_o.heuristics import extract_keywords
        from wiki_o.models import CodeBlock, SourceDocument

        doc = SourceDocument(
            path="/repo/api.md",
            rel_path="api.md",
            title="接口说明",
            raw_text="参考 [返回格式](format.md)。\n\n```json\n[]\n```\n\n```json\n{\"code\":0,\"message\":\"ok\"}\n```",
            code_blocks=[
                CodeBlock(language="json", content="[]"),
                CodeBlock(language="json", content='{\"code\":0,\"message\":\"ok\"}'),
            ],
        )

        keywords = extract_keywords(doc, include_errors=False)

        self.assertNotIn("format.md", keywords)
        self.assertNotIn("[]", keywords)
        self.assertNotIn('{"code":0,"message":"ok"}', keywords)

    def test_error_title_wins_over_template_subject(self):
        from wiki_o.heuristics import suggest_page_type
        from wiki_o.models import SourceDocument

        doc = SourceDocument(
            path="/repo/template-errors.md",
            rel_path="template-errors.md",
            title="模板报错整理",
            raw_text="这里整理 Variable \"user\" is not defined 和条件渲染失败。",
        )

        self.assertEqual(suggest_page_type(doc), "error")

    def test_token_expired_title_is_error_page(self):
        from wiki_o.heuristics import suggest_page_type
        from wiki_o.models import SourceDocument

        doc = SourceDocument(
            path="/repo/token-expired.md",
            rel_path="token-expired.md",
            title="Token 过期问题",
            raw_text='如果接口返回 {"code":401,"message":"token expired"}，需要刷新 token。',
        )

        self.assertEqual(suggest_page_type(doc), "error")


if __name__ == "__main__":
    unittest.main()
