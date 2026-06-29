from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Heading:
    level: int
    text: str
    anchor: str


@dataclass(frozen=True)
class CodeBlock:
    language: str
    content: str


@dataclass(frozen=True)
class Link:
    text: str
    target: str


@dataclass(frozen=True)
class Section:
    heading: str
    level: int
    content: str


@dataclass(frozen=True)
class SourceDocument:
    path: str
    rel_path: str
    title: str
    raw_text: str
    headings: list[Heading] = field(default_factory=list)
    code_blocks: list[CodeBlock] = field(default_factory=list)
    links: list[Link] = field(default_factory=list)
    sections: list[Section] = field(default_factory=list)


@dataclass(frozen=True)
class PageProfile:
    source_path: str
    suggested_type: str
    title: str
    summary: str
    when_to_read: list[str] = field(default_factory=list)
    keywords: list[str] = field(default_factory=list)
    error_patterns: list[str] = field(default_factory=list)
    task_patterns: list[str] = field(default_factory=list)
    applies_to: list[str] = field(default_factory=list)
    related_paths: list[str] = field(default_factory=list)
    confidence: str = "low"
    needs_review: bool = True


@dataclass(frozen=True)
class RouteEntry:
    intent: str
    match: list[str]
    target: str
    title: str
    summary: str
    confidence: str
    needs_review: bool
    source: list[str]
