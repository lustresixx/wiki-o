# wiki-o

Developer Navigation Wiki Builder.

`wiki-o` scans Markdown developer docs and generates agent-friendly navigation indexes without rewriting source files by default.

## Quick Start

```bash
python -m wiki_o.cli build --source ./old-wiki --output ./dist/wiki-o
```

Outputs:

- `wiki/index.md`
- `wiki/<domain>/index.md`
- `agent-index/routes.json`
- `agent-index/keywords.json`
- `agent-index/source-map.json`
- `reports/quality-report.md`
