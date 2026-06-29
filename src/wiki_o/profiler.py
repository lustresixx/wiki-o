from __future__ import annotations

from wiki_o.heuristics import detect_error_patterns, extract_keywords, suggest_page_type
from wiki_o.models import PageProfile, SourceDocument


class HeuristicProfiler:
    def profile(self, doc: SourceDocument) -> PageProfile:
        page_type = suggest_page_type(doc)
        errors = detect_error_patterns(doc) if page_type == "error" else []
        keywords = extract_keywords(doc, include_errors=page_type == "error")
        confidence = "medium" if page_type != "unknown" else "low"
        domain = _domain_for(doc, page_type)
        route_terms = _route_terms(errors, _task_patterns(doc, page_type), keywords)
        return PageProfile(
            source_path=doc.rel_path,
            suggested_type=page_type,
            title=doc.title,
            summary=_summary(doc),
            when_to_read=_when_to_read(doc, page_type, errors, keywords),
            keywords=keywords,
            error_patterns=errors,
            task_patterns=_task_patterns(doc, page_type),
            applies_to=[],
            related_paths=[link.target for link in doc.links],
            confidence=confidence,
            needs_review=page_type == "unknown",
            project_scope=["common"],
            domain=domain,
            knowledge_type=page_type,
            language_or_dsl=_language_or_dsl_for(doc, domain),
            scenario=_scenario_for(doc, page_type, domain),
            route_terms=route_terms,
            evidence=_evidence_for(doc),
        )


def _summary(doc: SourceDocument) -> str:
    for line in doc.raw_text.splitlines():
        clean = line.strip()
        if clean and not clean.startswith("#") and not clean.startswith("```"):
            return clean[:220]
    return f"Documentation page: {doc.title}"


def _when_to_read(doc: SourceDocument, page_type: str, errors: list[str], keywords: list[str]) -> list[str]:
    if page_type == "error" and errors:
        return [f"遇到 {errors[0]} 相关报错时阅读。"]
    if page_type == "syntax" and keywords:
        return [f"需要查询 {keywords[0]} 相关语法或配置写法时阅读。"]
    if page_type == "workflow":
        return [f"需要执行 {doc.title} 相关开发流程时阅读。"]
    if page_type == "convention":
        return [f"需要确认 {doc.title} 相关开发规范时阅读。"]
    return [f"需要了解 {doc.title} 时阅读。"]


def _task_patterns(doc: SourceDocument, page_type: str) -> list[str]:
    if page_type != "workflow":
        return []
    title = doc.title.strip()
    return [title] if title else []


ALLOWED_TYPES = {"error", "syntax", "convention", "workflow", "example", "api_contract", "concept", "unknown"}
ALLOWED_CONFIDENCE = {"high", "medium", "low"}


class LLMProfiler:
    def __init__(self, llm_client):
        self.llm_client = llm_client
        self.fallback = HeuristicProfiler()
        self.llm_calls = 0
        self.llm_failures = 0
        self.failure_messages: list[str] = []

    def profile(self, doc: SourceDocument) -> PageProfile:
        heuristic = self.fallback.profile(doc)
        try:
            self.llm_calls += 1
            data = self.llm_client.complete_json(_profile_prompt(doc, heuristic))
        except Exception as exc:
            self.llm_failures += 1
            if len(self.failure_messages) < 5:
                self.failure_messages.append(f"{type(exc).__name__}: {str(exc)[:200]}")
            return heuristic

        suggested_type = str(data.get("suggested_type") or heuristic.suggested_type)
        if suggested_type not in ALLOWED_TYPES:
            suggested_type = heuristic.suggested_type
        confidence = str(data.get("confidence") or heuristic.confidence)
        if confidence not in ALLOWED_CONFIDENCE:
            confidence = heuristic.confidence
        keywords = _list(data.get("keywords")) or heuristic.keywords
        error_patterns = _list(data.get("error_patterns"))
        task_patterns = _list(data.get("task_patterns"))
        route_terms = _list(data.get("route_terms")) or _route_terms(error_patterns, task_patterns, keywords) or heuristic.route_terms

        return PageProfile(
            source_path=doc.rel_path,
            suggested_type=suggested_type,
            title=doc.title,
            summary=str(data.get("summary") or heuristic.summary),
            when_to_read=_list(data.get("when_to_read")) or heuristic.when_to_read,
            keywords=keywords,
            error_patterns=error_patterns,
            task_patterns=task_patterns,
            applies_to=_list(data.get("applies_to")) or heuristic.applies_to,
            related_paths=heuristic.related_paths,
            confidence=confidence,
            needs_review=bool(data.get("needs_review", suggested_type == "unknown" or confidence == "low")),
            project_scope=_list(data.get("project_scope")) or heuristic.project_scope,
            domain=str(data.get("domain") or heuristic.domain),
            knowledge_type=str(data.get("knowledge_type") or suggested_type or heuristic.knowledge_type),
            language_or_dsl=str(data.get("language_or_dsl") or heuristic.language_or_dsl),
            scenario=_list(data.get("scenario")) or heuristic.scenario,
            route_terms=route_terms,
            evidence=_list(data.get("evidence")) or heuristic.evidence,
        )


def _profile_prompt(doc: SourceDocument, heuristic: PageProfile) -> str:
    code_preview = "\n\n".join(block.content[:500] for block in doc.code_blocks[:5])
    heading_text = "\n".join(f"{'#' * h.level} {h.text}" for h in doc.headings[:20])
    content_preview = doc.raw_text[:12000]
    return f"""Classify this developer wiki page for an agent navigation index.

Return JSON with keys: suggested_type, summary, when_to_read, keywords, error_patterns, task_patterns, applies_to, confidence, needs_review, project_scope, domain, knowledge_type, language_or_dsl, scenario, route_terms, evidence.
Allowed suggested_type and knowledge_type values: error, syntax, convention, workflow, example, api_contract, concept, unknown.
Use facet fields to support multi-project and multi-DSL routing:
- project_scope: list of projects this page applies to; use ["common"] if unknown or platform-wide.
- domain: concise area such as template, permission, api, frontend, runtime, backend, build, deployment, general.
- language_or_dsl: special language or DSL name, such as template-dsl; empty string if none.
- scenario: concrete task/problem contexts.
- route_terms: terms an agent or developer would actually search.
- evidence: short source excerpts that support the classification. Do not invent facts.
Prefer concrete query routes over abstract topic labels.

File: {doc.rel_path}
Title: {doc.title}
Heuristic type: {heuristic.suggested_type}
Heuristic domain: {heuristic.domain}
Heuristic language_or_dsl: {heuristic.language_or_dsl}

Headings:
{heading_text}

Code preview:
{code_preview}

Content preview:
{content_preview}
"""


def _domain_for(doc: SourceDocument, page_type: str) -> str:
    path = doc.rel_path.lower().replace("\\", "/")
    title = doc.title.lower()
    text = f"{doc.rel_path}\n{doc.title}\n{doc.raw_text[:1000]}".lower()

    # Path is the strongest structural signal, then title. Incidental examples such
    # as 403 in an API page should not move the page into the permission domain.
    if path.startswith("api/"):
        return "api"
    if path.startswith("frontend/"):
        return "frontend"
    if path.startswith("runtime/"):
        return "runtime"
    if path.startswith("template/"):
        return "template"
    if path.startswith("auth/"):
        return "permission"

    if any(term in title for term in ["api", "接口", "返回格式", "response"]):
        return "api"
    if any(term in title for term in ["前端", "页面", "组件", "路由"]):
        return "frontend"
    if any(term in title for term in ["运行时", "上下文", "context"]):
        return "runtime"
    if any(term in title for term in ["模板", "template", "handlebars"]):
        return "template"
    if any(term in title for term in ["权限", "permission", "token", "登录", "认证"]):
        return "permission"

    if any(term in text for term in ["template", "模板", "handlebars", "{{"]):
        return "template"
    if any(term in text for term in ["permission", "权限", "403", "scope", "role"]):
        return "permission"
    if any(term in text for term in ["api", "接口", "response", "返回格式"]):
        return "api"
    if any(term in text for term in ["frontend", "前端", "component", "route", "页面"]):
        return "frontend"
    if any(term in text for term in ["runtime", "运行时", "context"]):
        return "runtime"
    if page_type == "api_contract":
        return "api"
    return "general"

def _language_or_dsl_for(doc: SourceDocument, domain: str) -> str:
    text = f"{doc.rel_path}\n{doc.title}\n{doc.raw_text[:1000]}".lower()
    languages = {block.language.lower() for block in doc.code_blocks if block.language}
    if domain == "template" or "handlebars" in languages or "{{" in text:
        return "template-dsl"
    if "tsx" in languages or "react" in text:
        return "tsx"
    if "typescript" in languages or "ts" in languages:
        return "typescript"
    if "json" in languages:
        return "json"
    return ""


def _scenario_for(doc: SourceDocument, page_type: str, domain: str) -> list[str]:
    values = [doc.title.strip()] if doc.title.strip() else []
    if domain != "general":
        values.append(domain)
    if page_type != "unknown":
        values.append(page_type)
    return _dedupe(values)[:5]


def _route_terms(errors: list[str], tasks: list[str], keywords: list[str]) -> list[str]:
    return _dedupe(errors + tasks + keywords)[:12]


def _evidence_for(doc: SourceDocument) -> list[str]:
    values: list[str] = []
    for line in doc.raw_text.splitlines():
        clean = line.strip()
        if clean and not clean.startswith("#") and not clean.startswith("```"):
            values.append(clean[:180])
            break
    if not values and doc.title:
        values.append(doc.title)
    return values


def _list(value) -> list[str]:
    if not value:
        return []
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    return [str(value).strip()] if str(value).strip() else []


def _dedupe(items: list[str]) -> list[str]:
    out: list[str] = []
    for item in items:
        item = item.strip()
        if item and item not in out:
            out.append(item)
    return out