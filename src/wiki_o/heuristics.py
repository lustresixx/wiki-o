from __future__ import annotations

import re

from wiki_o.models import SourceDocument

EXPLICIT_ERROR_RE = re.compile(
    r"Variable\s+\"[^\"]+\"\s+is\s+not\s+defined|Permission denied|HTTP\s+[45]\d{2}|\b[45]\d{2}\b|[A-Z][A-Za-z0-9_]*(?:Error|Exception)\b|not defined|undefined",
    re.IGNORECASE,
)
CODE_TOKEN_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)+")


def detect_error_patterns(doc: SourceDocument) -> list[str]:
    found: list[str] = []
    for match in EXPLICIT_ERROR_RE.finditer(doc.raw_text):
        value = match.group(0).strip()
        if re.fullmatch(r"[45]\d{2}", value) and re.search(rf"HTTP\s+{value}", doc.raw_text, re.IGNORECASE):
            value = f"HTTP {value}"
        if value.lower() in {item.lower() for item in found}:
            continue
        found.append(value)
    return found


def suggest_page_type(doc: SourceDocument) -> str:
    text = f"{doc.title}\n{doc.raw_text}".lower()
    if any(term in text for term in ["报错", "error", "exception", "failed", "not defined", "undefined", "permission denied", "403", "500"]):
        return "error"
    if any(term in text for term in ["语法", "syntax", "dsl", "{{", "schema", "配置字段", "config"]):
        return "syntax"
    if any(term in text for term in ["规范", "约定", "必须", "禁止", "convention", "rule"]):
        return "convention"
    if any(term in text for term in ["流程", "步骤", "如何", "workflow", "接入", "新增", "add ", "create "]):
        return "workflow"
    if any(term in text for term in ["示例", "example", "demo", "正确写法", "错误写法"]):
        return "example"
    return "unknown"


def extract_keywords(doc: SourceDocument) -> list[str]:
    keywords: list[str] = []

    def add(value: str) -> None:
        value = value.strip()
        if value and value not in keywords:
            keywords.append(value)

    for error in detect_error_patterns(doc):
        add(error)
    for token in CODE_TOKEN_RE.findall(doc.raw_text):
        add(token)
    for block in doc.code_blocks:
        content = block.content.strip()
        if content and len(content) <= 160:
            add(content)
        for token in CODE_TOKEN_RE.findall(content):
            add(token)
    for heading in doc.headings[:4]:
        add(heading.text)
    return keywords[:24]
