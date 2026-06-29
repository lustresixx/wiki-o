# Usage

## Build With Heuristics

PowerShell:

```powershell
$env:PYTHONPATH="src"
python -m wiki_o.cli build --source .\tests\fixtures\sample_wiki --output .\.tmp\sample-output
```

Linux:

```bash
PYTHONPATH=src python -m wiki_o.cli build --source ./tests/fixtures/sample_wiki --output ./.tmp/sample-output
```

## Build With LLM Hybrid Profiling

Create `.env` from `.env.example`, fill `WIKIO_LLM_BASE_URL`, `WIKIO_LLM_API_KEY`, and `WIKIO_LLM_MODEL`, then run:

```bash
PYTHONPATH=src python -m wiki_o.cli build --source ./old-wiki --output ./dist/wiki-o --env-file .env --profile-mode hybrid
```

If LLM settings are missing, `wiki-o` falls back to heuristic mode.

## Outputs

- `wiki/index.md`: root routing index for agents and humans.
- `wiki/<domain>/index.md`: domain-specific routing index.
- `agent-index/routes.json`: structured routes for skills/MCP.
- `agent-index/keywords.json`: keyword-to-target index.
- `agent-index/errors.json`: error-only route index.
- `agent-index/tasks.json`: workflow/task-only route index.
- `agent-index/source-map.json`: source page metadata.
- `reports/quality-report.md`: low-confidence and weak page report.
