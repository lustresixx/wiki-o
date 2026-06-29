from __future__ import annotations

import json
import re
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
            "project_scope": profile.project_scope,
            "domain": profile.domain,
            "knowledge_type": profile.knowledge_type,
            "language_or_dsl": profile.language_or_dsl,
            "scenario": profile.scenario,
            "route_terms": profile.route_terms,
            "evidence": profile.evidence,
        }
        for profile in sorted(profiles, key=lambda item: item.source_path)
    ]
    return json.dumps({"sources": sources}, ensure_ascii=False, indent=2) + "\n"


def render_facets_json(routes: list[RouteEntry]) -> str:
    payload = {
        "facets": _facet_summary(routes),
        "routes": [asdict(route) for route in sorted(routes, key=lambda item: (item.domain, item.title, item.target))],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"


def render_domain_routes_json(domain: str, routes: list[RouteEntry]) -> str:
    selected = [route for route in routes if _facet_value(route.domain, "general") == domain]
    payload = {"domain": domain, "routes": [asdict(route) for route in sorted(selected, key=lambda item: (item.title, item.target))]}
    return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"


def render_project_routes_json(project: str, routes: list[RouteEntry]) -> str:
    selected = [route for route in routes if project in _project_scope(route)]
    payload = {"project": project, "routes": [asdict(route) for route in sorted(selected, key=lambda item: (item.domain, item.title, item.target))]}
    return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"


def render_facets_markdown(routes: list[RouteEntry]) -> str:
    facets = _facet_summary(routes)
    lines = ["# 多维知识索引", "", "这个索引用于按项目、领域、知识类型和 DSL 缩小 agent 的检索范围。", ""]
    sections = [
        ("项目", "projects"),
        ("领域", "domains"),
        ("知识类型", "knowledge_types"),
        ("语言或 DSL", "languages_or_dsls"),
        ("场景", "scenarios"),
    ]
    for title, key in sections:
        values = facets.get(key, [])
        if not values:
            continue
        lines.extend([f"## {title}", ""])
        for value in values:
            lines.append(f"- {value}")
        lines.append("")

    lines.extend(["## 路由", ""])
    for route in sorted(routes, key=lambda item: (item.domain, item.title, item.target)):
        parts = [route.domain, route.knowledge_type]
        if route.language_or_dsl:
            parts.append(route.language_or_dsl)
        scope = ", ".join(_project_scope(route))
        lines.append(f"- `{route.target}`: {route.title} [{scope} | {' / '.join(parts)}]")
        if route.route_terms:
            lines.append(f"  - 查询词：{'、'.join(route.route_terms[:6])}")
    return "\n".join(lines).rstrip() + "\n"


def target_for_generated_domain_index(domain: str) -> PurePosixPath:
    return PurePosixPath("wiki") / domain / "index.md"


def render_errors_json(routes: list[RouteEntry]) -> str:
    errors = [asdict(route) for route in routes if route.intent == "error_lookup"]
    return json.dumps({"errors": errors}, ensure_ascii=False, indent=2) + "\n"


def render_tasks_json(routes: list[RouteEntry]) -> str:
    tasks = [asdict(route) for route in routes if route.intent == "workflow_lookup"]
    return json.dumps({"tasks": tasks}, ensure_ascii=False, indent=2) + "\n"


def facet_filename(value: str) -> str:
    clean = _facet_value(value, "general").lower()
    clean = re.sub(r"[^a-z0-9._-]+", "-", clean).strip("-._")
    return clean or "general"


def collect_domains(routes: list[RouteEntry]) -> list[str]:
    return sorted({_facet_value(route.domain, "general") for route in routes})


def collect_projects(routes: list[RouteEntry]) -> list[str]:
    projects: set[str] = set()
    for route in routes:
        projects.update(_project_scope(route))
    return sorted(projects)


def _facet_summary(routes: list[RouteEntry]) -> dict[str, list[str]]:
    projects: set[str] = set()
    domains: set[str] = set()
    knowledge_types: set[str] = set()
    languages_or_dsls: set[str] = set()
    scenarios: set[str] = set()
    for route in routes:
        projects.update(_project_scope(route))
        domains.add(_facet_value(route.domain, "general"))
        knowledge_types.add(_facet_value(route.knowledge_type, "unknown"))
        if route.language_or_dsl:
            languages_or_dsls.add(route.language_or_dsl)
        scenarios.update(item for item in route.scenario if item)
    return {
        "projects": sorted(projects),
        "domains": sorted(domains),
        "knowledge_types": sorted(knowledge_types),
        "languages_or_dsls": sorted(languages_or_dsls),
        "scenarios": sorted(scenarios),
    }


def _project_scope(route: RouteEntry) -> list[str]:
    values = [item for item in route.project_scope if item]
    return values or ["common"]


def _facet_value(value: str, default: str) -> str:
    value = (value or "").strip()
    return value or default
