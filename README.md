# wiki-o

Developer Navigation Wiki Builder.

`wiki-o` scans Markdown developer docs and generates agent-friendly navigation indexes without rewriting source files by default. It is designed for Windows and Linux native Python environments and does not require Docker, WSL, databases, or background services.

## What It Generates

```text
output/
  wiki/
    index.md
    errors/index.md
    syntax/index.md
    workflows/index.md
  agent-index/
    routes.json
    keywords.json
    errors.json
    tasks.json
    source-map.json
  reports/
    quality-report.md
```

## Quick Start

From this repository:

```bash
$env:PYTHONPATH="src"   # PowerShell
python -m wiki_o.cli build --source tests/fixtures/sample_wiki --output .tmp/sample-output
```

Linux/macOS:

```bash
PYTHONPATH=src python -m wiki_o.cli build --source tests/fixtures/sample_wiki --output .tmp/sample-output
```

Run tests:

```bash
python -m unittest discover -s tests -v
```

## Model Configuration

Heuristic mode works without a model. To enable OpenAI-compatible relay or DeepSeek-style endpoints, create `.env` from `.env.example` and run with `--env-file .env --profile-mode hybrid`.

```bash
python -m wiki_o.cli build --source ./old-wiki --output ./dist/wiki-o --env-file .env --profile-mode hybrid
```

## Search Integration Recommendation

Existing skills or MCP tools should search in this order:

1. `agent-index/routes.json`
2. domain indexes under `wiki/*/index.md`
3. target Markdown document
4. existing RAG
5. Git/code BFS for implementation details
