from __future__ import annotations

import re

from wiki_o.models import SourceDocument

EXPLICIT_ERROR_RE = re.compile(
    r"Variable\s+\"[^\"]+\"\s+is\s+not\s+defined|Permission denied|HTTP\s+[45]\d{2}|\b[45]\d{2}\b|[A-Z][A-Za-z0-9_]*(?:Error|Exception)\b|not defined|undefined|token expired",
    re.IGNORECASE,
)
CODE_TOKEN_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)+")


def detect_error_patterns(doc: SourceDocument) -> list[str]:
    found: list[str] = []
    seen: set[str] = set()
    for match in EXPLICIT_ERROR_RE.finditer(doc.raw_text):
        value = match.group(0).strip()
        if re.fullmatch(r"[45]\d{2}", value) and re.search(rf"HTTP\s+{value}", doc.raw_text, re.IGNORECASE):
            value = f"HTTP {value}"
        key = value.lower()
        if key in seen:
            continue
        seen.add(key)
        found.append(value)
    return found


def suggest_page_type(doc: SourceDocument) -> str:
    title = doc.title.lower()
    text = f"{doc.title}\n{doc.raw_text}".lower()

    # Fallback only: prefer the page's declared subject over incidental examples.
    if _has_any(title, ["api", "接口", "返回格式", "response", "schema", "参数", "字段"]):
        return "api_contract"
    if _has_any(title, ["流程", "步骤", "workflow", "如何", "新增", "接入", "add ", "create "]):
        return "workflow"
    if _has_any(title, ["报错", "错误", "异常", "error", "exception", "排障", "troubleshooting", "过期", "expired"]):
        return "error"
    if _has_any(title, ["语法", "syntax", "dsl", "模板", "配置"]):
        return "syntax"
    if _has_any(title, ["规范", "约定", "convention", "命名"]):
        return "convention"
    if _has_any(title, ["示例", "example", "demo"]):
        return "example"

    if _has_any(text, ["报错", "常见报错", "错误原因", "排查步骤", "修复", "解决方法", "exception", "failed", "not defined", "undefined", "token expired"]):
        return "error"
    if _has_any(text, ["语法格式", "正确写法", "错误写法", "{{", "dsl"]):
        return "syntax"
    if _has_any(text, ["必须", "禁止", "规范", "约定"]):
        return "convention"
    if _has_any(text, ["按下面流程", "步骤", "新增", "接入", "workflow"]):
        return "workflow"
    return "unknown"


def _has_any(text: str, terms: list[str]) -> bool:
    return any(term in text for term in terms)


def extract_keywords(doc: SourceDocument, include_errors: bool = True) -> list[str]:
    keywords: list[str] = []

    def add(value: str) -> None:
        value = value.strip()
        if value and not _is_query_noise(value) and value not in keywords:
            keywords.append(value)

    if include_errors:
        for error in detect_error_patterns(doc):
            add(error)
    for token in CODE_TOKEN_RE.findall(doc.raw_text):
        add(token)
    for block in doc.code_blocks:
        content = block.content.strip()
        if content and "\n" not in content and len(content) <= 100:
            add(content)
        for token in CODE_TOKEN_RE.findall(content):
            add(token)
    for heading in doc.headings[:4]:
        add(heading.text)
    return keywords[:24]


def _is_query_noise(value: str) -> bool:
    lowered = value.lower()
    if lowered.endswith((".md", ".markdown")):
        return True
    if value in {"[]", "{}"}:
        return True
    if (value.startswith("{") and value.endswith("}")) or (value.startswith("[") and value.endswith("]")):
        return True
    return False
