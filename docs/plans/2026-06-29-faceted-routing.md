# Faceted Routing Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Add backward-compatible multi-dimensional route facets so wiki-o can support multiple projects, DSLs, domains, and error families without one long fixed-category list.

**Architecture:** Extend the existing `PageProfile` and `RouteEntry` dataclasses with facet fields, teach heuristic and LLM profilers to populate them, and add renderers for aggregate facet indexes plus project/domain shards. Existing outputs remain compatible.

**Tech Stack:** Python 3.11+ standard library, dataclasses, unittest, JSON/Markdown renderers.

---

### Task 1: Add Facet Fields To Models

**Files:**
- Modify: `src/wiki_o/models.py`
- Test: `tests/test_faceted_routes.py`

**Step 1: Write the failing test**

Create `tests/test_faceted_routes.py` with a test that constructs a `RouteEntry` containing:

```python
project_scope=["common", "platform-admin"]
domain="template"
knowledge_type="error"
language_or_dsl="template-dsl"
scenario=["template-rendering"]
route_terms=["user is not defined"]
evidence=["模板变量不再注入顶层作用域"]
```

Assert `render_routes_json([route])` serializes those fields.

**Step 2: Run test to verify it fails**

Run:

```powershell
python -m unittest tests.test_faceted_routes -v
```

Expected: FAIL because `RouteEntry` does not accept facet fields yet.

**Step 3: Write minimal implementation**

Add facet fields with defaults to `PageProfile` and `RouteEntry`:

```python
project_scope: list[str] = field(default_factory=lambda: ["common"])
domain: str = "general"
knowledge_type: str = "unknown"
language_or_dsl: str = ""
scenario: list[str] = field(default_factory=list)
route_terms: list[str] = field(default_factory=list)
evidence: list[str] = field(default_factory=list)
```

**Step 4: Run test to verify it passes**

Run the same test. Expected: PASS.

**Step 5: Commit**

Commit after all tests are green.

### Task 2: Populate Facets In Profilers And Routes

**Files:**
- Modify: `src/wiki_o/profiler.py`
- Modify: `src/wiki_o/router.py`
- Modify: `src/wiki_o/heuristics.py` only if helper extraction is needed
- Test: `tests/test_faceted_routes.py`

**Step 1: Write failing tests**

Add tests for:

- Heuristic profile for `template/runtime-variables.md` yields `domain="template"`, `knowledge_type="syntax"`, `project_scope=["common"]`, `language_or_dsl="template-dsl"`.
- LLM profile preserves returned `project_scope`, `domain`, `knowledge_type`, `language_or_dsl`, `scenario`, `route_terms`, and `evidence`.
- `build_routes` copies facet fields from profile to route.

**Step 2: Run tests to verify failure**

Run:

```powershell
python -m unittest tests.test_faceted_routes -v
```

Expected: FAIL because profiler/router do not populate facets.

**Step 3: Implement minimal code**

- Add helper functions in `profiler.py`:
  - `_domain_for(doc, page_type)`
  - `_language_or_dsl_for(doc)`
  - `_scenario_for(doc, page_type)`
  - `_evidence_for(doc)`
- In `HeuristicProfiler`, set facet fields.
- In `LLMProfiler`, parse facet fields from model JSON, falling back to heuristic values.
- Update `_profile_prompt` to request the new JSON keys.
- In `router.build_routes`, copy profile facet fields and use `route_terms` as the first source of match terms.

**Step 4: Run tests**

Run:

```powershell
python -m unittest tests.test_faceted_routes -v
python -m unittest discover -s tests -v
```

Expected: all tests pass.

**Step 5: Commit**

Commit this behavior separately.

### Task 3: Render Facet Index Files

**Files:**
- Modify: `src/wiki_o/renderers.py`
- Modify: `src/wiki_o/pipeline.py`
- Test: `tests/test_faceted_outputs.py`

**Step 1: Write failing tests**

Build a temporary wiki with two docs in different domains/projects and assert output includes:

```text
agent-index/facets.json
agent-index/domains/template.json
agent-index/projects/common.json
wiki/facets/index.md
```

Assert `facets.json` has aggregate lists for projects, domains, knowledge types, languages/DSLs, and scenarios.

**Step 2: Run tests to verify failure**

Run:

```powershell
python -m unittest tests.test_faceted_outputs -v
```

Expected: FAIL because files do not exist.

**Step 3: Implement minimal renderers**

Add:

- `render_facets_json(routes)`
- `render_domain_routes_json(domain, routes)`
- `render_project_routes_json(project, routes)`
- `render_facets_markdown(routes)`

Update `pipeline.build_navigation_wiki` to create:

- `agent-index/facets.json`
- `agent-index/domains/*.json`
- `agent-index/projects/*.json`
- `wiki/facets/index.md`

**Step 4: Run tests**

Run:

```powershell
python -m unittest tests.test_faceted_outputs -v
python -m unittest discover -s tests -v
```

Expected: all tests pass.

**Step 5: Commit**

Commit this output layer separately.

### Task 4: Documentation And Real Sample Verification

**Files:**
- Modify: `README.md`
- Optional: `docs/usage.md`

**Step 1: Update docs**

Document:

- What facets are.
- Which new files are generated.
- Recommended agent lookup order.
- How this prevents long single-category indexes.

**Step 2: Run tests**

Run:

```powershell
python -m unittest discover -s tests -v
```

**Step 3: Run sample build**

Run:

```powershell
$env:PYTHONPATH="E:\Code\python\wiki-o\src"
python -m wiki_o.cli build --source C:\Users\lustresix\Desktop\wiki-o-test\old --output C:\Users\lustresix\Desktop\wiki-o-test\output-faceted --env-file E:\Code\python\wiki-o\.env
```

Expected CLI output includes profiler metadata. Generated output includes new facet files.

**Step 4: Commit and push**

Commit docs/sample-compatible code and push `main`.
