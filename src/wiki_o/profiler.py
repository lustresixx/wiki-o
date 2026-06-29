from __future__ import annotations

from wiki_o.heuristics import detect_error_patterns, extract_keywords, suggest_page_type
from wiki_o.models import PageProfile, SourceDocument


class HeuristicProfiler:
    def profile(self, doc: SourceDocument) -> PageProfile:
        page_type = suggest_page_type(doc)
        errors = detect_error_patterns(doc) if page_type == "error" else []
        keywords = extract_keywords(doc, include_errors=page_type == "error")
        confidence = "medium" if page_type != "unknown" else "low"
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

        return PageProfile(
            source_path=doc.rel_path,
            suggested_type=suggested_type,
            title=doc.title,
            summary=str(data.get("summary") or heuristic.summary),
            when_to_read=_list(data.get("when_to_read")) or heuristic.when_to_read,
            keywords=_list(data.get("keywords")) or heuristic.keywords,
            error_patterns=_list(data.get("error_patterns")),
            task_patterns=_list(data.get("task_patterns")),
            applies_to=_list(data.get("applies_to")) or heuristic.applies_to,
            related_paths=heuristic.related_paths,
            confidence=confidence,
            needs_review=bool(data.get("needs_review", suggested_type == "unknown" or confidence == "low")),
        )


def _profile_prompt(doc: SourceDocument, heuristic: PageProfile) -> str:
    code_preview = "\n\n".join(block.content[:500] for block in doc.code_blocks[:5])
    heading_text = "\n".join(f"{'#' * h.level} {h.text}" for h in doc.headings[:20])
    content_preview = doc.raw_text[:12000]
    return f"""Classify this developer wiki page for an agent navigation index.

Return JSON with keys: suggested_type, summary, when_to_read, keywords, error_patterns, task_patterns, applies_to, confidence, needs_review.
Allowed suggested_type values: error, syntax, convention, workflow, example, api_contract, concept, unknown.
Prefer concrete query routes over abstract topic labels. Do not invent facts.

File: {doc.rel_path}
Title: {doc.title}
Heuristic type: {heuristic.suggested_type}

Headings:
{heading_text}

Code preview:
{code_preview}

Content preview:
{content_preview}
"""


def _list(value) -> list[str]:
    if not value:
        return []
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    return [str(value).strip()] if str(value).strip() else []