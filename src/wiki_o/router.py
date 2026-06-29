from __future__ import annotations

from wiki_o.models import PageProfile, RouteEntry

INTENT_BY_TYPE = {
    "error": "error_lookup",
    "syntax": "syntax_lookup",
    "convention": "convention_lookup",
    "workflow": "workflow_lookup",
    "example": "example_lookup",
    "api_contract": "api_contract_lookup",
}


def build_routes(profiles: list[PageProfile]) -> list[RouteEntry]:
    routes: list[RouteEntry] = []
    for profile in profiles:
        routes.append(
            RouteEntry(
                intent=INTENT_BY_TYPE.get(profile.suggested_type, "general_lookup"),
                match=_match_terms(profile),
                target=profile.source_path,
                title=profile.title,
                summary=profile.summary,
                confidence=profile.confidence,
                needs_review=profile.needs_review,
                source=[profile.source_path],
                project_scope=profile.project_scope,
                domain=profile.domain,
                knowledge_type=profile.knowledge_type,
                language_or_dsl=profile.language_or_dsl,
                scenario=profile.scenario,
                route_terms=profile.route_terms,
                evidence=profile.evidence,
            )
        )
    return routes


def _match_terms(profile: PageProfile) -> list[str]:
    terms: list[str] = []
    for group in [profile.route_terms, profile.error_patterns, profile.task_patterns, profile.keywords]:
        for item in group:
            if item and item not in terms:
                terms.append(item)
    if not terms and profile.title:
        terms.append(profile.title)
    return terms[:12]
