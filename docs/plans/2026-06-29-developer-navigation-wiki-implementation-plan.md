
# Developer Navigation Wiki Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Build `wiki-o`, an offline Developer Navigation Wiki Builder that scans messy Markdown/Git wiki sources and generates agent-friendly navigation indexes, metadata, and quality reports without rewriting original content by default.

**Architecture:** The tool is a Python CLI pipeline with deterministic Markdown parsing first, LLM-assisted page profiling second, and index/report generation last. Generated wiki indexes and agent JSON indexes are views over source documents, with source refs preserved for auditability.

**Tech Stack:** Python 3.11+, pathlib, dataclasses or pydantic, PyYAML, click, pytest, optional LLM provider adapter behind an interface.

---

## 1. MVP Scope

The MVP must:

1. Read a source directory containing Markdown files.
2. Parse each Markdown file into a source document model.
3. Extract deterministic signals: title, headings, code blocks, links, possible errors, possible keywords.
4. Produce a page profile for each source page.
5. Generate root index, domain indexes, agent JSON indexes, and quality reports.
6. Never overwrite original source files.
7. Mark uncertain routes as `needs_review` instead of pretending confidence is high.

MVP does not rewrite all original Wiki pages, auto-merge duplicates, auto-resolve conflicts, run a web server, replace the existing skill/RAG/Git search, or require WeKnora integration.

## 2. Repository Layout

Create this structure in `E:\Code\python\wiki-o`:

```text
wiki-o/
  README.md
  pyproject.toml
  src/wiki_o/
    __init__.py
    cli.py
    config.py
    models.py
    markdown_parser.py
    heuristics.py
    profiler.py
    router.py
    renderers.py
    reports.py
    pipeline.py
    llm/
      __init__.py
      base.py
      fake.py
      openai_compatible.py
  tests/
    fixtures/sample_wiki/
    test_markdown_parser.py
    test_heuristics.py
    test_profiler.py
    test_router.py
    test_renderers.py
    test_reports.py
    test_pipeline.py
    test_cli.py
  docs/plans/
```

## 3. Core Data Model

Create `src/wiki_o/models.py` with dataclasses:

```python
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
```

Use these page types first: `error`, `syntax`, `convention`, `workflow`, `example`, `api_contract`, `concept`, `unknown`.

Use these intents first: `error_lookup`, `syntax_lookup`, `convention_lookup`, `workflow_lookup`, `example_lookup`, `api_contract_lookup`, `general_lookup`.

## 4. CLI Contract

Provide one command first:

```bash
wiki-o build --source ./old-wiki --output ./output
```

Options:

```text
--source PATH             source wiki/docs directory
--output PATH             generated output directory
--config PATH             optional config file
--profile-mode heuristic  heuristic only; default for MVP
--profile-mode llm        use LLM profiler when configured
--dry-run                 parse and report, do not write generated wiki/index files
--verbose                 show progress
```

## 5. Implementation Tasks

### Task 1: Project Skeleton

**Files:**
- Create: `pyproject.toml`
- Create: `README.md`
- Create: `src/wiki_o/__init__.py`
- Create: `src/wiki_o/cli.py`
- Test: `tests/test_cli_import.py`

**Step 1: Write failing import test**

```python
def test_cli_module_imports():
    import wiki_o.cli
    assert wiki_o.cli is not None
```

**Step 2: Run test**

Run: `pytest tests/test_cli_import.py -v`

Expected: FAIL because package does not exist.

**Step 3: Implement minimal package**

`pyproject.toml` should define project metadata, `click`, `pyyaml`, pytest dev dependency, `wiki-o = "wiki_o.cli:main"`, and `pythonpath = ["src"]` for pytest.

`src/wiki_o/cli.py`:

```python
import click

@click.group()
def main() -> None:
    """Developer Navigation Wiki Builder."""

@main.command()
def version() -> None:
    click.echo("wiki-o 0.1.0")
```

**Step 4: Run test**

Run: `pytest tests/test_cli_import.py -v`

Expected: PASS.

**Step 5: Commit**

```bash
git add pyproject.toml README.md src tests
git commit -m "chore: scaffold wiki-o project"
```

### Task 2: Core Models

**Files:**
- Create: `src/wiki_o/models.py`
- Test: `tests/test_models.py`

**Step 1: Write model tests**

Test constructing `SourceDocument`, `PageProfile`, and `RouteEntry` with realistic values.

**Step 2: Run test**

Run: `pytest tests/test_models.py -v`

Expected: FAIL.

**Step 3: Implement dataclasses**

Use the data model from section 3.

**Step 4: Run test**

Run: `pytest tests/test_models.py -v`

Expected: PASS.

**Step 5: Commit**

```bash
git add src/wiki_o/models.py tests/test_models.py
git commit -m "feat: define wiki navigation models"
```

### Task 3: Markdown Parser

**Files:**
- Create: `src/wiki_o/markdown_parser.py`
- Test: `tests/test_markdown_parser.py`

**Step 1: Write parser test**

Test that a Markdown file with headings, link, and code block produces title, headings, links, code blocks, and sections.

**Step 2: Run test**

Run: `pytest tests/test_markdown_parser.py -v`

Expected: FAIL.

**Step 3: Implement parser**

Use regex-based MVP parser:

- `HEADING_RE = r"^(#{1,6})\s+(.+?)\s*$"`
- fenced code block extraction
- Markdown link extraction
- first H1 as title; fallback to file stem
- heading slug generation that preserves CJK

**Step 4: Run test**

Run: `pytest tests/test_markdown_parser.py -v`

Expected: PASS.

**Step 5: Commit**

```bash
git add src/wiki_o/markdown_parser.py tests/test_markdown_parser.py
git commit -m "feat: parse markdown source documents"
```

### Task 4: Heuristic Signal Extraction

**Files:**
- Create: `src/wiki_o/heuristics.py`
- Test: `tests/test_heuristics.py`

**Step 1: Write tests**

Cover:

- `detect_error_patterns()` finds `Permission denied`, `HTTP 403`, `not defined`, `Exception`, `Error`.
- `suggest_page_type()` maps error-like pages to `error`.
- `suggest_page_type()` maps syntax-like pages to `syntax`.
- `extract_keywords()` includes code-ish terms like `context.user` and short code blocks like `{{ context.user.name }}`.

**Step 2: Run test**

Run: `pytest tests/test_heuristics.py -v`

Expected: FAIL.

**Step 3: Implement heuristics**

Implement simple deterministic helpers:

```python
def detect_error_patterns(doc: SourceDocument) -> list[str]: ...
def suggest_page_type(doc: SourceDocument) -> str: ...
def extract_keywords(doc: SourceDocument) -> list[str]: ...
```

Initial classification rules:

```text
error: 报错, error, exception, failed, not defined, undefined, 403, 500
syntax: 语法, syntax, DSL, {{, schema, 配置字段
convention: 规范, 约定, 必须, 禁止, convention
workflow: 流程, 步骤, 如何, workflow, 接入, 新增
example: 示例, example, demo, 正确写法, 错误写法
unknown: no confident signal
```

**Step 4: Run test**

Run: `pytest tests/test_heuristics.py -v`

Expected: PASS.

**Step 5: Commit**

```bash
git add src/wiki_o/heuristics.py tests/test_heuristics.py
git commit -m "feat: extract deterministic wiki signals"
```

### Task 5: Heuristic Profiler

**Files:**
- Create: `src/wiki_o/profiler.py`
- Test: `tests/test_profiler.py`

**Step 1: Write tests**

Test that `HeuristicProfiler().profile(doc)` returns a `PageProfile` with:

- source path
- suggested type
- title
- summary
- when_to_read
- keywords
- confidence
- needs_review

**Step 2: Run test**

Run: `pytest tests/test_profiler.py -v`

Expected: FAIL.

**Step 3: Implement profiler**

Implement:

```python
class HeuristicProfiler:
    def profile(self, doc: SourceDocument) -> PageProfile:
        ...
```

Rules:

- Use `suggest_page_type()` for type.
- Use first non-heading line as summary, max 180 chars.
- Use detected error as `when_to_read` for error pages.
- Use first keyword as `when_to_read` for syntax pages.
- Use `confidence = medium` when type is known, else low.
- Use `needs_review = True` when type is unknown.

**Step 4: Run test**

Run: `pytest tests/test_profiler.py -v`

Expected: PASS.

**Step 5: Commit**

```bash
git add src/wiki_o/profiler.py tests/test_profiler.py
git commit -m "feat: create heuristic page profiles"
```

### Task 6: Route Builder

**Files:**
- Create: `src/wiki_o/router.py`
- Test: `tests/test_router.py`

**Step 1: Write tests**

Test that one `PageProfile(type=error)` creates a route:

```text
intent = error_lookup
target = profile.source_path
match includes error patterns, keywords, title
source includes profile.source_path
```

**Step 2: Run test**

Run: `pytest tests/test_router.py -v`

Expected: FAIL.

**Step 3: Implement route builder**

Implement:

```python
INTENT_BY_TYPE = {
    "error": "error_lookup",
    "syntax": "syntax_lookup",
    "convention": "convention_lookup",
    "workflow": "workflow_lookup",
    "example": "example_lookup",
    "api_contract": "api_contract_lookup",
}

def build_routes(profiles: list[PageProfile]) -> list[RouteEntry]: ...
```

`match` should deduplicate terms from:

1. error patterns
2. task patterns
3. keywords
4. title

Limit match terms to 12 per route for readability.

**Step 4: Run test**

Run: `pytest tests/test_router.py -v`

Expected: PASS.

**Step 5: Commit**

```bash
git add src/wiki_o/router.py tests/test_router.py
git commit -m "feat: build agent route entries"
```

### Task 7: Render Root Index and JSON Indexes

**Files:**
- Create: `src/wiki_o/renderers.py`
- Test: `tests/test_renderers.py`

**Step 1: Write tests**

Cover:

- `render_root_index(routes)` includes `# 开发知识入口`.
- Error routes appear under `如果你遇到报错`.
- Syntax routes appear under `如果你要查特殊语法`.
- `render_routes_json(routes)` returns valid JSON.
- `render_keywords_json(routes)` returns valid JSON with keyword-target pairs.

**Step 2: Run test**

Run: `pytest tests/test_renderers.py -v`

Expected: FAIL.

**Step 3: Implement renderers**

Root index grouping:

```text
error_lookup        -> 如果你遇到报错
syntax_lookup       -> 如果你要查特殊语法
convention_lookup   -> 如果你要查开发规范
workflow_lookup     -> 如果你要开发功能
example_lookup      -> 如果你要查示例
api_contract_lookup -> 如果你要查接口或配置约定
general_lookup      -> 其他问题
```

Each route line:

```markdown
- keyword1、keyword2、keyword3 -> `target.md`：Title _(needs review)_
```

JSON output:

```json
{
  "routes": [ ... ]
}
```

```json
{
  "keywords": [
    {"keyword": "context.user", "target": "template.md", "intent": "syntax_lookup", "title": "模板变量"}
  ]
}
```

**Step 4: Run test**

Run: `pytest tests/test_renderers.py -v`

Expected: PASS.

**Step 5: Commit**

```bash
git add src/wiki_o/renderers.py tests/test_renderers.py
git commit -m "feat: render navigation indexes"
```

### Task 8: Domain Indexes

**Files:**
- Modify: `src/wiki_o/renderers.py`
- Test: `tests/test_domain_indexes.py`

**Step 1: Write tests**

Test `render_domain_index("errors", routes)` contains:

- title `# errors 索引`
- target path
- route keywords
- summary

**Step 2: Run test**

Run: `pytest tests/test_domain_indexes.py -v`

Expected: FAIL.

**Step 3: Implement domain renderer**

Add domain mapping:

```python
DOMAIN_BY_INTENT = {
    "error_lookup": "errors",
    "syntax_lookup": "syntax",
    "convention_lookup": "conventions",
    "workflow_lookup": "workflows",
    "example_lookup": "examples",
    "api_contract_lookup": "api-contracts",
    "general_lookup": "misc",
}
```

Add:

```python
def render_domain_index(domain: str, routes: list[RouteEntry]) -> str: ...
```

**Step 4: Run test**

Run: `pytest tests/test_domain_indexes.py -v`

Expected: PASS.

**Step 5: Commit**

```bash
git add src/wiki_o/renderers.py tests/test_domain_indexes.py
git commit -m "feat: render domain navigation indexes"
```

### Task 9: Quality Report

**Files:**
- Create: `src/wiki_o/reports.py`
- Test: `tests/test_reports.py`

**Step 1: Write tests**

Test report includes:

- `# Wiki Quality Report`
- source page count
- route count
- needs review count
- unknown pages under `## Needs Review`

**Step 2: Run test**

Run: `pytest tests/test_reports.py -v`

Expected: FAIL.

**Step 3: Implement report renderer**

Implement:

```python
def render_quality_report(profiles: list[PageProfile], routes: list[RouteEntry]) -> str: ...
```

Report sections:

```text
Summary
Page Types
Needs Review
Weak Pages
```

Weak page rule for MVP:

- low confidence
- no keywords
- no when_to_read

**Step 4: Run test**

Run: `pytest tests/test_reports.py -v`

Expected: PASS.

**Step 5: Commit**

```bash
git add src/wiki_o/reports.py tests/test_reports.py
git commit -m "feat: render wiki quality report"
```

### Task 10: Pipeline

**Files:**
- Create: `src/wiki_o/pipeline.py`
- Test: `tests/test_pipeline.py`

**Step 1: Write integration test**

Create a temp source directory with one Markdown file. Run `build_navigation_wiki(source, output)`. Assert these files exist:

```text
output/wiki/index.md
output/wiki/errors/index.md or output/wiki/syntax/index.md
output/agent-index/routes.json
output/agent-index/keywords.json
output/agent-index/source-map.json
output/reports/quality-report.md
```

Also assert the source file was not modified.

**Step 2: Run test**

Run: `pytest tests/test_pipeline.py -v`

Expected: FAIL.

**Step 3: Implement pipeline**

Implement:

```python
def build_navigation_wiki(source: Path, output: Path) -> None:
    docs = parse all *.md under source
    profiles = profile docs
    routes = build routes
    write root index
    write domain indexes
    write routes.json
    write keywords.json
    write source-map.json
    write quality-report.md
```

Important rules:

- Sort file paths for deterministic output.
- Create output directories if missing.
- Do not write into source directory unless output is explicitly inside source.
- If no Markdown files exist, still write empty indexes and a report.

**Step 4: Run test**

Run: `pytest tests/test_pipeline.py -v`

Expected: PASS.

**Step 5: Commit**

```bash
git add src/wiki_o/pipeline.py tests/test_pipeline.py
git commit -m "feat: build navigation wiki pipeline"
```

### Task 11: CLI Build Command

**Files:**
- Modify: `src/wiki_o/cli.py`
- Test: `tests/test_cli.py`

**Step 1: Write CLI test**

Use `click.testing.CliRunner`:

```python
result = CliRunner().invoke(main, ["build", "--source", str(source), "--output", str(output)])
assert result.exit_code == 0
assert (output / "wiki" / "index.md").exists()
```

**Step 2: Run test**

Run: `pytest tests/test_cli.py -v`

Expected: FAIL.

**Step 3: Implement CLI**

Add command:

```python
@main.command()
@click.option("--source", "source_path", required=True, type=click.Path(exists=True, file_okay=False, path_type=Path))
@click.option("--output", "output_path", required=True, type=click.Path(file_okay=False, path_type=Path))
def build(source_path: Path, output_path: Path) -> None:
    build_navigation_wiki(source=source_path, output=output_path)
    click.echo(f"Generated navigation wiki at {output_path}")
```

**Step 4: Run test**

Run: `pytest tests/test_cli.py -v`

Expected: PASS.

**Step 5: Commit**

```bash
git add src/wiki_o/cli.py tests/test_cli.py
git commit -m "feat: add build cli command"
```

### Task 12: Source Map

**Files:**
- Modify: `src/wiki_o/renderers.py`
- Modify: `src/wiki_o/pipeline.py`
- Test: `tests/test_source_map.py`

**Step 1: Write test**

Assert `agent-index/source-map.json` contains one entry per source page:

```json
{
  "sources": [
    {
      "path": "template.md",
      "title": "模板变量",
      "suggested_type": "syntax",
      "keywords": ["context.user"],
      "confidence": "medium",
      "needs_review": false
    }
  ]
}
```

**Step 2: Run test**

Run: `pytest tests/test_source_map.py -v`

Expected: FAIL.

**Step 3: Implement source map renderer**

Add:

```python
def render_source_map_json(profiles: list[PageProfile]) -> str: ...
```

Update pipeline to write it.

**Step 4: Run test**

Run: `pytest tests/test_source_map.py -v`

Expected: PASS.

**Step 5: Commit**

```bash
git add src/wiki_o/renderers.py src/wiki_o/pipeline.py tests/test_source_map.py
git commit -m "feat: generate source map index"
```

### Task 13: Config Overrides

**Files:**
- Create: `src/wiki_o/config.py`
- Modify: `src/wiki_o/pipeline.py`
- Modify: `src/wiki_o/cli.py`
- Test: `tests/test_config.py`

**Step 1: Write config test**

Input YAML:

```yaml
route_overrides:
  template.md:
    type: syntax
    title: 模板变量语法
    keywords:
      - template variable
      - context.user
```

Assert loader returns override for `template.md`.

**Step 2: Run test**

Run: `pytest tests/test_config.py -v`

Expected: FAIL.

**Step 3: Implement config loader**

Create dataclasses:

```python
@dataclass(frozen=True)
class RouteOverride:
    type: str | None = None
    title: str | None = None
    keywords: list[str] = field(default_factory=list)

@dataclass(frozen=True)
class WikiOConfig:
    route_overrides: dict[str, RouteOverride] = field(default_factory=dict)
```

Implement:

```python
def load_config(path: Path | None) -> WikiOConfig: ...
```

Update pipeline to apply overrides after profiling.

**Step 4: Run test**

Run: `pytest tests/test_config.py -v`

Expected: PASS.

**Step 5: Commit**

```bash
git add src/wiki_o/config.py src/wiki_o/pipeline.py src/wiki_o/cli.py tests/test_config.py
git commit -m "feat: support route override config"
```

### Task 14: LLM Profiler Interface

**Files:**
- Create: `src/wiki_o/llm/base.py`
- Create: `src/wiki_o/llm/fake.py`
- Modify: `src/wiki_o/profiler.py`
- Test: `tests/test_llm_profiler.py`

**Step 1: Write fake LLM test**

Use a fake LLM that returns structured JSON:

```python
{
  "suggested_type": "syntax",
  "summary": "Explains context variables.",
  "when_to_read": ["Need context.user syntax"],
  "keywords": ["context.user"],
  "confidence": "high"
}
```

Assert `LLMProfiler(fake).profile(doc)` returns those values while preserving source path and title.

**Step 2: Run test**

Run: `pytest tests/test_llm_profiler.py -v`

Expected: FAIL.

**Step 3: Implement interface**

`llm/base.py`:

```python
class LLMClient(Protocol):
    def complete_json(self, prompt: str) -> dict[str, Any]: ...
```

`llm/fake.py` stores prompts and returns configured response.

`LLMProfiler` should:

- Build a prompt with title, headings, code block previews, and raw text preview.
- Ask for strict JSON.
- Validate suggested type against allowed types.
- Fallback to `HeuristicProfiler` if required fields are missing.

**Step 4: Run test**

Run: `pytest tests/test_llm_profiler.py -v`

Expected: PASS.

**Step 5: Commit**

```bash
git add src/wiki_o/llm src/wiki_o/profiler.py tests/test_llm_profiler.py
git commit -m "feat: add llm page profiler interface"
```

### Task 15: Documentation

**Files:**
- Modify: `README.md`
- Create: `docs/usage.md`
- Create: `docs/output-format.md`

**Step 1: Update README**

Include:

- What wiki-o does.
- What it does not do.
- Why it exists.
- Example command.
- Output structure.
- Existing skill integration sketch.

**Step 2: Add usage doc**

Example:

```bash
wiki-o build --source ./old-wiki --output ./dist/wiki-o
```

Review flow:

```text
1. Inspect dist/wiki/index.md
2. Inspect dist/reports/quality-report.md
3. Wire skill to read dist/agent-index/routes.json first
```

**Step 3: Add output format doc**

Document:

- `routes.json`
- `keywords.json`
- `source-map.json`
- Markdown root index
- Markdown domain indexes

**Step 4: Run tests**

Run: `pytest -q`

Expected: PASS.

**Step 5: Commit**

```bash
git add README.md docs
git commit -m "docs: document wiki-o usage and outputs"
```

## 6. Evaluation Plan

After MVP pipeline works, create:

```text
evals/queries.yml
```

Example:

```yaml
queries:
  - query: 'Variable "user" is not defined'
    expected_target: 'template-runtime.md'
  - query: '如何新增页面'
    expected_target: 'add-page.md'
```

Future evaluation command:

```bash
wiki-o eval --index ./output/agent-index/routes.json --queries ./evals/queries.yml
```

Metrics:

- top-1 route hit rate
- top-3 route hit rate
- no-route rate
- needs-review hit rate

## 7. Integration Guidance for Existing Skill

The current skill should remain thin. Suggested search order:

```text
1. Read `agent-index/routes.json` for route match.
2. If high confidence, fetch target Markdown.
3. If medium/low confidence, read `wiki/index.md` or domain index.
4. If still insufficient, call existing RAG.
5. For implementation-level questions, call Git BFS/code search.
```

Skill instructions should tell the agent:

- Prefer source-backed target docs over free-form RAG snippets.
- Use RAG as fallback or context expansion.
- If route has `needs_review = true`, verify with source docs before final answer.
- When answering, cite target Markdown path and original source path if available.

## 8. Acceptance Checklist

MVP is acceptable when:

- `wiki-o build --source <dir> --output <dir>` runs on a sample wiki.
- Output contains root index, at least one domain index, routes, keywords, source map, and quality report.
- Tests pass with `pytest -q`.
- No source files are modified.
- Every generated route has a target and source.
- Unknown/low-confidence pages appear in quality report.
- A simple skill can route a known query through `routes.json` to the expected Markdown file.

## 9. Follow-up Design Work

After MVP, consider:

1. LLM-assisted route generation with strict JSON schema.
2. Duplicate and conflict reports.
3. Suggested page split reports.
4. Agent query eval harness.
5. MCP/search service integration.
6. Incremental build cache.
7. Manual override UI or YAML config improvements.
8. Optional generation of standardized short pages from existing source sections.

---

Plan complete and saved to `docs/plans/2026-06-29-developer-navigation-wiki-implementation-plan.md`. Two execution options:

1. **Subagent-Driven (this session)** - dispatch fresh subagent per task, review between tasks, fast iteration.
2. **Parallel Session (separate)** - open new session with executing-plans, batch execution with checkpoints.

Which approach?

## 10. Addendum: Cross-Platform and Model Configuration Requirements

This implementation must be platform-neutral.

Hard requirements:

- Must run on native Windows.
- Must run on native Linux.
- Must not require Docker.
- Must not require WSL.
- Must not require Redis/Postgres/Qdrant for MVP.
- Must use Python file APIs instead of shell commands for core logic.
- Must use `pathlib.Path` for filesystem paths.
- Must write logical Markdown/JSON paths with `/` separators.

Model configuration:

- LLM configuration is read from `.env`.
- Expected default provider is OpenAI-compatible relay/proxy.
- Required env vars for LLM mode:
  - `WIKIO_LLM_BASE_URL`
  - `WIKIO_LLM_API_KEY`
  - `WIKIO_LLM_MODEL`
- Missing LLM config must not break heuristic mode.
- `temperature` should default to `0`.
- Invalid JSON from model must fallback to heuristic profiling and be reported.

Embedding configuration:

- Embedding is optional and disabled by default.
- If enabled, default provider is local Ollama over HTTP, not CLI.
- Suggested env vars:
  - `WIKIO_EMBEDDING_ENABLED=false`
  - `WIKIO_OLLAMA_BASE_URL=http://127.0.0.1:11434`
  - `WIKIO_EMBEDDING_MODEL=nomic-embed-text`
- Ollama failures should skip embedding-powered reports, not fail the build.

See also: `docs/plans/2026-06-29-developer-navigation-wiki-technical-design.md`.

## 12. Confirmed Decisions From User

Confirmed on 2026-06-29:

1. Python can be fixed to `3.11+`.
2. The LLM is provided through a company relay/custom URL, not necessarily OpenAI-compatible. The implementation must keep the LLM client behind an adapter interface and support a `custom_url` provider.
3. The model endpoint supports structured JSON output / JSON mode.
4. The model context window is approximately `1M`, so long page profiling can be more generous, but the tool should still chunk or preview inputs for cost and quality control.
5. The MVP default can remain heuristic/hybrid as designed. Recommended default is still `heuristic`, with `hybrid` enabled when `.env` is configured.
6. Input wiki is mainly Markdown.
7. It is allowed to send code blocks and error logs to the LLM relay.
8. Embedding model can be flexible; local Ollama remains optional and disabled by default.

### Updated LLM Client Requirement

The LLM layer should not hard-code OpenAI-compatible assumptions. It should expose:

```text
LLMClient.complete_json(prompt, schema_hint) -> dict
```

and support at least two providers:

```text
openai_compatible
custom_url
```

For `custom_url`, the exact request body, auth style, and response JSON path should be configurable once the relay contract is known.

Proposed `.env` additions:

```env
WIKIO_LLM_PROVIDER=custom_url
WIKIO_LLM_URL=https://your-relay.example.com/your-endpoint
WIKIO_LLM_API_KEY=replace-me
WIKIO_LLM_MODEL=your-model-name
WIKIO_LLM_JSON_MODE=true
```

Open remaining implementation detail: obtain one sample request/response for the relay endpoint, preferably as a curl example with sensitive values redacted.

## 13. Correction: LLM Relay Is OpenAI-Compatible

Follow-up clarification: the company relay uses OpenAI-compatible request/response format; only the URL differs.

Implementation should therefore prioritize the `openai_compatible` provider with configurable base URL:

```env
WIKIO_LLM_PROVIDER=openai_compatible
WIKIO_LLM_BASE_URL=https://your-relay.example.com/v1
WIKIO_LLM_API_KEY=replace-me
WIKIO_LLM_MODEL=your-model-name
WIKIO_LLM_JSON_MODE=true
```

The earlier `custom_url` adapter can remain a future extension point, but it is not required for MVP.
