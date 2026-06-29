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


if __name__ == "__main__":
    unittest.main()
