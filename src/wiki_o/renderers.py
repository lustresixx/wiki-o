from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import asdict
from pathlib import PurePosixPath

from wiki_o.models import PageProfile, RouteEntry

SECTION_BY_INTENT = {
    "error_lookup": "如果你遇到报错",
    "syntax_lookup": "如果你要查特殊语法",
    "convention_lookup": "如果你要查开发规范",
    "workflow_lookup": "如果你要开发功能",
    "example_lookup": "如果你要查示例",
    "api_contract_lookup": "如果你要查接口或配置约定",
    "general_lookup": "其他问题",
}

DOMAIN_BY_INTENT = {
    "error_lookup": "errors",
    "syntax_lookup": "syntax",
    "convention_lookup": "conventions",
    "workflow_lookup": "workflows",
    "example_lookup": "examples",
    "api_contract_lookup": "api-contracts",
    "general_lookup": "misc",
}


def render_root_index(routes: list[RouteEntry]) -> str:
    grouped: dict[str, list[RouteEntry]] = defaultdict(list)
    for route in routes:
        grouped[route.intent].append(route)

    lines = ["# 开发知识入口", "", "这个索引用于帮助 agent 根据问题类型快速定位应该阅读的文档。", ""]
    for intent, section_title in SECTION_BY_INTENT.items():
        items = sorted(grouped.get(intent, []), key=lambda item: (item.needs_review, item.title, item.target))
        if not items:
            continue
        lines.extend([f"## {section_title}", ""])
        for route in items:
            match = "、".join(route.match[:5]) or route.title
            review = " _(needs review)_" if route.needs_review else ""
            lines.append(f"- {match} -> `{route.target}`：{route.title}{review}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def render_domain_index(domain: str, routes: list[RouteEntry]) -> str:
    lines = [f"# {domain} 索引", "", "本索引按具体问题入口列出相关文档。", ""]
    for route in sorted(routes, key=lambda item: (item.needs_review, item.title, item.target)):
        review = " _(needs review)_" if route.needs_review else ""
        lines.append(f"- `{route.target}`: {route.title}{review}")
        if route.match:
            lines.append(f"  - 关键词：{'、'.join(route.match[:8])}")
        if route.summary:
            lines.append(f"  - 摘要：{route.summary}")
    return "\n".join(lines).rstrip() + "\n"


def render_routes_json(routes: list[RouteEntry]) -> str:
    return json.dumps({"routes": [asdict(route) for route in routes]}, ensure_ascii=False, indent=2) + "\n"


def render_keywords_json(routes: list[RouteEntry]) -> str:
    items: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for route in routes:
        for keyword in route.match:
            key = (keyword, route.target)
            if key in seen:
                continue
            seen.add(key)
            items.append({"keyword": keyword, "target": route.target, "intent": route.intent, "title": route.title})
    return json.dumps({"keywords": items}, ensure_ascii=False, indent=2) + "\n"


def render_source_map_json(profiles: list[PageProfile]) -> str:
    sources = [
        {
            "path": profile.source_path,
            "title": profile.title,
            "suggested_type": profile.suggested_type,
            "keywords": profile.keywords,
            "confidence": profile.confidence,
            "needs_review": profile.needs_review,
        }
        for profile in sorted(profiles, key=lambda item: item.source_path)
    ]
    return json.dumps({"sources": sources}, ensure_ascii=False, indent=2) + "\n"


def target_for_generated_domain_index(domain: str) -> PurePosixPath:
    return PurePosixPath("wiki") / domain / "index.md"

def render_errors_json(routes: list[RouteEntry]) -> str:
    errors = [asdict(route) for route in routes if route.intent == "error_lookup"]
    return json.dumps({"errors": errors}, ensure_ascii=False, indent=2) + "\n"


def render_tasks_json(routes: list[RouteEntry]) -> str:
    tasks = [asdict(route) for route in routes if route.intent == "workflow_lookup"]
    return json.dumps({"tasks": tasks}, ensure_ascii=False, indent=2) + "\n"

