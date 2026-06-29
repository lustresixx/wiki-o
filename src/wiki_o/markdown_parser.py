from __future__ import annotations

import re
from pathlib import Path

from wiki_o.models import CodeBlock, Heading, Link, Section, SourceDocument

HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$", re.MULTILINE)
CODE_BLOCK_RE = re.compile(r"```([^\n`]*)\n(.*?)```", re.DOTALL)
LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")


def slugify_heading(text: str) -> str:
    slug = text.strip().lower()
    slug = re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "-", slug)
    return slug.strip("-") or "section"


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        return path.read_text(encoding="utf-8", errors="replace")


def logical_rel_path(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix()


def parse_markdown_file(path: Path, root: Path) -> SourceDocument:
    raw = read_text(path)
    headings = [
        Heading(level=len(match.group(1)), text=match.group(2).strip(), anchor=slugify_heading(match.group(2)))
        for match in HEADING_RE.finditer(raw)
    ]
    code_blocks = [
        CodeBlock(language=match.group(1).strip(), content=match.group(2).strip())
        for match in CODE_BLOCK_RE.finditer(raw)
    ]
    links = [Link(text=match.group(1), target=match.group(2)) for match in LINK_RE.finditer(raw)]
    title = headings[0].text if headings else path.stem.replace("-", " ").replace("_", " ").title()
    return SourceDocument(
        path=str(path),
        rel_path=logical_rel_path(path, root),
        title=title,
        raw_text=raw,
        headings=headings,
        code_blocks=code_blocks,
        links=links,
        sections=extract_sections(raw),
    )


def extract_sections(raw: str) -> list[Section]:
    matches = list(HEADING_RE.finditer(raw))
    sections: list[Section] = []
    for index, match in enumerate(matches):
        start = match.end()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(raw)
        sections.append(Section(heading=match.group(2).strip(), level=len(match.group(1)), content=raw[start:end].strip()))
    return sections
