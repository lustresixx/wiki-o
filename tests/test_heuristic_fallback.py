import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
sys.path.insert(0, str(SRC))


class HeuristicFallbackTests(unittest.TestCase):
    def test_workflow_title_wins_over_incidental_error_mention(self):
        from wiki_o.heuristics import suggest_page_type
        from wiki_o.models import SourceDocument

        doc = SourceDocument(
            path="/repo/add-page.md",
            rel_path="add-page.md",
            title="新增页面流程",
            raw_text="新增页面时注册路由。如果忘记配置 scope，可能出现 Permission denied。",
        )

        self.assertEqual(suggest_page_type(doc), "workflow")

    def test_api_contract_title_wins_over_error_response_example(self):
        from wiki_o.heuristics import suggest_page_type
        from wiki_o.models import SourceDocument

        doc = SourceDocument(
            path="/repo/response-format.md",
            rel_path="response-format.md",
            title="API 返回格式",
            raw_text='错误格式示例：{"code":403,"message":"Permission denied"}',
        )

        self.assertEqual(suggest_page_type(doc), "api_contract")


if __name__ == "__main__":
    unittest.main()
