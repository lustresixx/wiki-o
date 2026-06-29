from __future__ import annotations

from wiki_o.heuristics import detect_error_patterns, extract_keywords, suggest_page_type
from wiki_o.models import PageProfile, SourceDocument


class HeuristicProfiler:
    def profile(self, doc: SourceDocument) -> PageProfile:
        page_type = suggest_page_type(doc)
        errors = detect_error_patterns(doc)
        keywords = extract_keywords(doc)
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
