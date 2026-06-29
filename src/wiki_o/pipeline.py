from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

from wiki_o.config import Settings
from wiki_o.llm.openai_compatible import OpenAICompatibleClient
from wiki_o.markdown_parser import parse_markdown_file
from wiki_o.profiler import HeuristicProfiler, LLMProfiler
from wiki_o.renderers import (
    DOMAIN_BY_INTENT,
    collect_domains,
    collect_projects,
    facet_filename,
    render_domain_index,
    render_domain_routes_json,
    render_errors_json,
    render_facets_json,
    render_facets_markdown,
    render_keywords_json,
    render_project_routes_json,
    render_root_index,
    render_routes_json,
    render_source_map_json,
    render_tasks_json,
)
from wiki_o.reports import render_quality_report
from wiki_o.router import build_routes


def build_navigation_wiki(
    source: Path | str,
    output: Path | str,
    settings: Settings | None = None,
    profile_mode: str | None = None,
    llm_client=None,
) -> None:
    source_path = Path(source).resolve()
    output_path = Path(output).resolve()
    settings = settings or Settings()
    effective_profile_mode = profile_mode or settings.profile_mode
    profiler = _make_profiler(settings, effective_profile_mode, llm_client=llm_client)

    docs = [parse_markdown_file(path, source_path) for path in sorted(source_path.rglob("*.md")) if path.is_file()]
    profiles = [profiler.profile(doc) for doc in docs]
    routes = build_routes(profiles)

    wiki_dir = output_path / "wiki"
    agent_index_dir = output_path / "agent-index"
    reports_dir = output_path / "reports"
    wiki_dir.mkdir(parents=True, exist_ok=True)
    agent_index_dir.mkdir(parents=True, exist_ok=True)
    reports_dir.mkdir(parents=True, exist_ok=True)

    (wiki_dir / "index.md").write_text(render_root_index(routes), encoding="utf-8")
    (agent_index_dir / "routes.json").write_text(render_routes_json(routes), encoding="utf-8")
    (agent_index_dir / "keywords.json").write_text(render_keywords_json(routes), encoding="utf-8")
    (agent_index_dir / "errors.json").write_text(render_errors_json(routes), encoding="utf-8")
    (agent_index_dir / "tasks.json").write_text(render_tasks_json(routes), encoding="utf-8")
    (agent_index_dir / "source-map.json").write_text(render_source_map_json(profiles), encoding="utf-8")
    (agent_index_dir / "facets.json").write_text(render_facets_json(routes), encoding="utf-8")
    (agent_index_dir / "run-metadata.json").write_text(
        json.dumps(_run_metadata(settings, effective_profile_mode, profiler, llm_client), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    (reports_dir / "quality-report.md").write_text(render_quality_report(profiles, routes), encoding="utf-8")

    facet_wiki_dir = wiki_dir / "facets"
    facet_wiki_dir.mkdir(parents=True, exist_ok=True)
    (facet_wiki_dir / "index.md").write_text(render_facets_markdown(routes), encoding="utf-8")

    domain_json_dir = agent_index_dir / "domains"
    domain_json_dir.mkdir(parents=True, exist_ok=True)
    for domain in collect_domains(routes):
        (domain_json_dir / f"{facet_filename(domain)}.json").write_text(render_domain_routes_json(domain, routes), encoding="utf-8")

    project_json_dir = agent_index_dir / "projects"
    project_json_dir.mkdir(parents=True, exist_ok=True)
    for project in collect_projects(routes):
        (project_json_dir / f"{facet_filename(project)}.json").write_text(render_project_routes_json(project, routes), encoding="utf-8")

    grouped: dict[str, list] = defaultdict(list)
    for route in routes:
        grouped[DOMAIN_BY_INTENT.get(route.intent, "misc")].append(route)
    for domain, domain_routes in grouped.items():
        domain_dir = wiki_dir / domain
        domain_dir.mkdir(parents=True, exist_ok=True)
        (domain_dir / "index.md").write_text(render_domain_index(domain, domain_routes), encoding="utf-8")


def _make_profiler(settings: Settings, profile_mode: str, llm_client=None):
    if profile_mode not in {"auto", "heuristic", "llm", "hybrid"}:
        profile_mode = "auto"
    if profile_mode == "heuristic":
        return HeuristicProfiler()
    if llm_client is not None:
        return LLMProfiler(llm_client)
    if not (settings.llm.base_url and settings.llm.api_key and settings.llm.model):
        return HeuristicProfiler()
    client = OpenAICompatibleClient(
        base_url=settings.llm.base_url,
        api_key=settings.llm.api_key,
        model=settings.llm.model,
        timeout_seconds=settings.llm.timeout_seconds,
        json_mode=settings.llm.json_mode,
    )
    return LLMProfiler(client)


def _run_metadata(settings: Settings, requested_profile_mode: str, profiler, llm_client=None) -> dict[str, object]:
    return {
        "requested_profile_mode": requested_profile_mode,
        "profiler": "llm" if isinstance(profiler, LLMProfiler) else "heuristic",
        "llm_configured": bool(llm_client is not None or (settings.llm.base_url and settings.llm.api_key and settings.llm.model)),
        "llm_provider": settings.llm.provider,
        "llm_model": settings.llm.model,
        "llm_calls": int(getattr(profiler, "llm_calls", 0)),
        "llm_failures": int(getattr(profiler, "llm_failures", 0)),
        "llm_failure_messages": list(getattr(profiler, "failure_messages", [])),
    }
