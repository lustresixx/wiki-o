# Developer Navigation Wiki Technical Design

## 1. 新增约束

本项目第一版应作为一个跨平台离线 CLI 工具交付，不依赖 Docker、WSL、Linux-only shell、后台服务或数据库。

必须支持：

- Windows 原生运行。
- Linux 原生运行。
- Python 虚拟环境运行。
- 输入/输出均为本地文件目录。
- LLM 通过 `.env` 配置的中转 API 调用。
- 如需要 embedding，默认走本地 Ollama，但 embedding 在 MVP 中应是可选能力，不作为主链路必需项。

不应该要求：

- Docker。
- docker compose。
- WSL。
- Redis/Postgres/Qdrant。
- 服务端常驻进程。
- 云端向量库。

这意味着 `wiki-o` 的第一版应是：

```text
Markdown/Git Wiki directory
        ↓
Python CLI
        ↓
Generated wiki indexes + agent indexes + reports
```

而不是一个完整在线知识库系统。

## 2. 推荐技术栈

### 2.1 Runtime

- Python 3.11+
- Windows / Linux compatible
- 不使用 shell-specific 脚本作为核心逻辑
- 文件路径统一使用 `pathlib.Path`
- 输出路径统一使用 `/` 作为 Markdown / JSON 中的逻辑路径

### 2.2 Python dependencies

MVP 建议依赖尽量少：

```toml
[project]
dependencies = [
  "click>=8.1.7",
  "python-dotenv>=1.0.1",
  "pyyaml>=6.0.1",
  "pydantic>=2.7.0",
  "httpx>=0.27.0",
]
```

测试依赖：

```toml
[project.optional-dependencies]
dev = [
  "pytest>=8.0.0",
  "ruff>=0.5.0",
]
```

可选依赖：

```toml
[project.optional-dependencies]
embedding = [
  "numpy>=1.26.0",
]
```

说明：

- `pydantic` 用于严格校验 LLM JSON 输出。
- `httpx` 用于调用 OpenAI-compatible 中转 API 和 Ollama。
- `python-dotenv` 用于读取 `.env`。
- embedding 第一版可以不依赖重型向量库，必要时只做内存相似度或本地 JSON cache。

## 3. 配置设计

### 3.1 `.env`

`.env` 只存环境和密钥，不存业务分类规则。

示例：

```env
# LLM provider, expected to be OpenAI-compatible unless otherwise configured.
WIKIO_LLM_PROVIDER=openai_compatible
WIKIO_LLM_BASE_URL=https://your-proxy.example.com/v1
WIKIO_LLM_API_KEY=replace-me
WIKIO_LLM_MODEL=your-model-name
WIKIO_LLM_TIMEOUT_SECONDS=60
WIKIO_LLM_MAX_RETRIES=2

# Optional embedding via local Ollama.
WIKIO_EMBEDDING_PROVIDER=ollama
WIKIO_OLLAMA_BASE_URL=http://127.0.0.1:11434
WIKIO_EMBEDDING_MODEL=nomic-embed-text
WIKIO_EMBEDDING_ENABLED=false

# Build behavior.
WIKIO_DEFAULT_PROFILE_MODE=heuristic
WIKIO_CACHE_DIR=.wiki-o-cache
```

原则：

- 缺少 LLM 配置时，工具仍能跑 heuristic mode。
- LLM mode 只有在显式启用时才调用模型。
- embedding 默认关闭，避免用户一运行就依赖 Ollama。

### 3.2 `wiki-o.yml`

`wiki-o.yml` 存项目级规则、分类、覆盖和路径。

示例：

```yaml
source:
  include:
    - "**/*.md"
  exclude:
    - "**/node_modules/**"
    - "**/.git/**"
    - "**/dist/**"

output:
  copy_source_docs: false
  logical_path_style: slash

profile:
  mode: heuristic # heuristic | llm | hybrid
  max_file_chars_for_llm: 12000
  max_section_chars_for_llm: 5000
  include_code_block_preview: true

taxonomy:
  types:
    error:
      label: 报错
      default_group: errors
    syntax:
      label: 语法
      default_group: syntax
    convention:
      label: 规范
      default_group: conventions
    workflow:
      label: 流程
      default_group: workflows
    example:
      label: 示例
      default_group: examples
    api_contract:
      label: 接口与配置约定
      default_group: api-contracts

  groups:
    runtime:
      label: 运行时
      include_types: [error, syntax, workflow]
    plugins:
      label: 插件开发
      include_types: [syntax, workflow, example]

route_overrides:
  template/runtime.md:
    type: syntax
    group: runtime
    title: 模板运行时变量
    keywords:
      - context.user
      - "{{ user.name }}"

pinned_routes:
  - match:
      - "Variable user is not defined"
      - "user 未定义"
    target: template/runtime.md
    intent: error_lookup
```

设计原则：

- `type` 稳定，服务 agent 理解。
- `group` 可配置，服务业务目录组织。
- `route_overrides` 用于人工纠正 LLM/heuristic 判断。
- `pinned_routes` 用于固定高价值入口，避免每次生成漂移。

## 4. 模块设计

### 4.1 `config.py`

职责：

- 读取 `.env`。
- 读取 `wiki-o.yml`。
- 合并 CLI 参数、YAML 配置、环境变量。
- 输出一个强类型 `Settings` 对象。

优先级：

```text
CLI args > wiki-o.yml > .env > default values
```

关键模型：

```python
class LLMSettings(BaseModel):
    provider: str = "openai_compatible"
    base_url: str | None = None
    api_key: str | None = None
    model: str | None = None
    timeout_seconds: int = 60
    max_retries: int = 2

class EmbeddingSettings(BaseModel):
    enabled: bool = False
    provider: str = "ollama"
    base_url: str = "http://127.0.0.1:11434"
    model: str = "nomic-embed-text"

class BuildSettings(BaseModel):
    profile_mode: Literal["heuristic", "llm", "hybrid"] = "heuristic"
    cache_dir: str = ".wiki-o-cache"
    max_file_chars_for_llm: int = 12000
    max_section_chars_for_llm: int = 5000
```

### 4.2 `markdown_parser.py`

职责：

- 跨平台读取 Markdown 文件。
- 提取 headings、sections、links、code blocks。
- 保留原始相对路径。
- 生成稳定 heading anchors。

注意：

- 不依赖系统命令。
- 不调用 grep/sed/rg。
- 文件编码默认 UTF-8，失败时可以 fallback 到 UTF-8-SIG。

### 4.3 `classifier / profiler.py`

职责：

- 将 `SourceDocument` 转为 `PageProfile`。
- 支持 heuristic、llm、hybrid 三种模式。

模式说明：

```text
heuristic: 只用规则，离线、可重复、无成本。
llm: 使用模型生成结构化画像。
hybrid: 先规则提取候选信号，再让 LLM 归类和补关键词。
```

建议默认：`heuristic`。

实际推荐开发阶段：先把 heuristic 跑通，再启用 hybrid。

### 4.4 `llm/client.py`

职责：

- 封装 OpenAI-compatible Chat Completions。
- 中转 URL/API key/model 从 `.env` 读取。
- 输出 JSON。
- 处理 timeout、retry、JSON parse error。

请求格式按 OpenAI-compatible 设计：

```http
POST {WIKIO_LLM_BASE_URL}/chat/completions
Authorization: Bearer {WIKIO_LLM_API_KEY}
Content-Type: application/json
```

Payload：

```json
{
  "model": "...",
  "messages": [
    {"role": "system", "content": "You classify developer wiki pages..."},
    {"role": "user", "content": "..."}
  ],
  "temperature": 0,
  "response_format": {"type": "json_object"}
}
```

如果中转不支持 `response_format`，需要配置：

```env
WIKIO_LLM_JSON_MODE=false
```

然后通过 prompt 强约束 JSON，并在本地做 parse/repair/fallback。

### 4.5 `embedding/ollama.py`

Embedding 不是 MVP 主链路，但可以为后续 duplicate/conflict 检测提供能力。

Ollama API：

```http
POST http://127.0.0.1:11434/api/embed
```

Payload：

```json
{
  "model": "nomic-embed-text",
  "input": ["text 1", "text 2"]
}
```

用途：

- 找疑似重复页面。
- 为 query eval 做相似召回。
- 为 route fallback 做关键词外的语义候选。

原则：

- 默认关闭。
- 如果 Ollama 不可用，工具不失败，只跳过 embedding 报告。
- embedding cache 写入 `.wiki-o-cache/embeddings.jsonl`。

### 4.6 `router.py`

职责：

- 从 PageProfile 生成 RouteEntry。
- 合并 pinned routes。
- 应用 route overrides。
- 生成 root index 和 domain index 所需的数据。

路由生成规则：

1. `error_patterns` 优先成为 `error_lookup` routes。
2. `task_patterns` 优先成为 `workflow_lookup` routes。
3. `keywords` 进入通用 match terms。
4. `needs_review` 会继续输出，但在 index 中标注。
5. pinned route 永远优先，且 confidence = high。

### 4.7 `renderers.py`

职责：

- 渲染 Markdown index。
- 渲染 JSON indexes。
- 保证输出稳定排序。

输出：

```text
wiki/index.md
wiki/<group>/index.md
agent-index/routes.json
agent-index/keywords.json
agent-index/errors.json
agent-index/tasks.json
agent-index/source-map.json
```

### 4.8 `reports.py`

职责：

- 输出质量报告。
- 标记需要人工审查的页面和路由。

MVP 报告：

- unknown pages。
- weak pages。
- orphan pages。
- long pages。

后续报告：

- duplicate candidates。
- conflict candidates。
- missing examples。
- missing source。

### 4.9 `pipeline.py`

职责：

串联：

```text
load settings
scan files
parse docs
profile docs
apply overrides
build routes
render outputs
render reports
```

## 5. LLM Prompt 设计

### 5.1 页面画像 Prompt

输入不要塞整库，只塞单页或 section 摘要。

Prompt 目标不是重写页面，而是生成页面画像：

```json
{
  "suggested_type": "error|syntax|convention|workflow|example|api_contract|concept|unknown",
  "group_hint": "errors|syntax|runtime|plugins|...",
  "summary": "...",
  "when_to_read": ["..."],
  "keywords": ["..."],
  "error_patterns": ["..."],
  "task_patterns": ["..."],
  "applies_to": ["..."],
  "confidence": "high|medium|low",
  "needs_review_reason": "..."
}
```

System prompt 要点：

```text
You are classifying developer documentation for coding agents.
Do not rewrite the document.
Do not invent missing facts.
Prefer concrete query routes over abstract topic labels.
If unsure, set confidence to low and needs_review_reason.
```

User prompt 包含：

- file path
- title
- headings
- code block previews
- error-like strings
- first N chars of content

### 5.2 Index 生成策略

不建议让 LLM 一次生成整个 root index。更稳的是：

1. 每页画像生成结构化 JSON。
2. 程序根据 JSON 确定性渲染 index。

原因：

- 输出稳定。
- 可测试。
- 可 diff。
- 可人工 override。
- 不会每次目录漂移。

LLM 可用于画像，不用于最终 Markdown 自由生成。

## 6. 跨平台实现注意事项

必须避免：

- shell 管道作为核心逻辑。
- 路径字符串手写 `\` 或 `/`。
- 假设大小写敏感文件系统。
- 假设 symlink 行为一致。
- 默认调用 `ollama` 命令行。

应该使用：

- `pathlib.Path` 做真实文件路径。
- `PurePosixPath` 或手动 replace 生成 Markdown 逻辑路径。
- `httpx` 调 Ollama HTTP API，而不是 CLI。
- pytest `tmp_path` 覆盖 Windows/Linux 路径。

## 7. CLI 详细设计

### 7.1 `build`

```bash
wiki-o build --source ./old-wiki --output ./dist/wiki-o
```

可选：

```bash
wiki-o build \
  --source ./old-wiki \
  --output ./dist/wiki-o \
  --config ./wiki-o.yml \
  --profile-mode hybrid \
  --verbose
```

### 7.2 `inspect`

后续命令，用于只扫描不生成：

```bash
wiki-o inspect --source ./old-wiki --output ./dist/wiki-o/reports
```

### 7.3 `eval`

后续命令，用于查询评估：

```bash
wiki-o eval --index ./dist/wiki-o/agent-index/routes.json --queries ./evals/queries.yml
```

## 8. 详细实施阶段

### Phase 1: Heuristic MVP

目标：无模型、无 embedding、全离线可跑。

交付：

- Markdown parser。
- Heuristic profiler。
- Route builder。
- Root/domain index。
- routes/keywords/source-map。
- quality report。
- CLI build。

验收：

```bash
wiki-o build --source ./fixtures/sample_wiki --output ./dist/sample
pytest -q
```

### Phase 2: Config and Overrides

目标：业务可控。

交付：

- `.env` loading。
- `wiki-o.yml`。
- taxonomy config。
- route overrides。
- pinned routes。

验收：

- 人工指定 `template/runtime.md` 为 syntax 后，输出分类必须遵守。
- pinned route 必须出现在 routes.json 和 root index。

### Phase 3: LLM Hybrid Profiling

目标：让 LLM 代替人工生成页面画像，但不自由生成最终 index。

交付：

- OpenAI-compatible client。
- JSON schema validation。
- retry / timeout / fallback。
- `--profile-mode llm|hybrid`。

验收：

- 缺少 `.env` 时 heuristic 仍可运行。
- LLM 返回非法 JSON 时 fallback 到 heuristic 并在 report 中记录。
- temperature 固定 0。

### Phase 4: Quality Reports v2

目标：发现 Wiki 混乱点。

交付：

- long page report。
- orphan route report。
- duplicate candidates，embedding 可选。
- conflict candidates，先基于关键词/标题/LLM 判断。

验收：

- 重复标题或相似关键词的页面出现在 duplicates report。
- 超过阈值字符数的页面出现在 long pages report。

### Phase 5: Skill Integration

目标：让现有 skill 用上结果。

交付：

- agent-index 使用说明。
- skill routing policy。
- query examples。
- eval set。

推荐查询顺序：

```text
routes.json exact/fuzzy match
  -> domain index
  -> target md
  -> existing RAG
  -> git/reference BFS
```

## 9. 测试策略

### 9.1 Unit tests

覆盖：

- config loading。
- Markdown parsing。
- heuristic extraction。
- route building。
- renderer deterministic output。
- report output。
- LLM fallback。

### 9.2 Integration tests

用 `tmp_path` 构造 mini wiki：

```text
source/
  template.md
  auth.md
  add-page.md
```

运行 build，检查 output。

### 9.3 Cross-platform tests

重点覆盖：

- Windows-style path input。
- nested directories。
- Chinese filenames。
- spaces in path。
- UTF-8 BOM。

### 9.4 Golden tests

对 sample wiki 固定输出 golden files：

```text
tests/golden/wiki/index.md
tests/golden/agent-index/routes.json
```

每次改 renderer 都需要更新 golden。

## 10. 还需要你补充的信息

为了进入实现，我还需要下面这些信息。不是现在必须全部给，但越早确定，返工越少。

### 必需信息

1. Python 版本要求：是否可以固定 Python 3.11+？
2. 你的中转 LLM API 是否 OpenAI-compatible？路径是不是 `/v1/chat/completions`？
3. 中转是否支持 `response_format: {"type":"json_object"}`？
4. 模型最大上下文大概是多少？
5. 你希望默认 `profile-mode` 是 `heuristic`、`llm` 还是 `hybrid`？我建议 MVP 默认 heuristic，人工确认后 hybrid。
6. 输入 wiki 主要是 Markdown 吗？有没有 HTML、Confluence、语雀、飞书导出？
7. 旧 wiki 是否在一个 Git 仓内？是否需要保留 Git history 或只读当前文件？
8. 输出目录希望放在源仓内，还是单独 `dist/`？

### 强烈建议补充

9. 给 5-10 个真实查询样例，例如“报错 xxx 怎么办”“如何新增 xxx”。
10. 给 5-10 个你认为整理得好的目标 md/index 示例。
11. 给 5 个现在 agent 经常查错的案例。
12. 是否有必须保密/不能送模型的文件路径或目录。
13. 是否允许把代码块/报错日志发送给 LLM 中转。
14. Ollama embedding 模型名称是否固定，比如 `nomic-embed-text` 还是公司指定模型。

### 可后置

15. 是否需要多语言输出。
16. 是否需要自动生成新 md 正文。
17. 是否需要和现有 skill 的具体接口对接。
18. 是否需要后续 MCP 化。

## 11. 推荐默认决策

如果你暂时没有明确答案，我建议默认：

```text
Python: 3.11+
运行方式: 本地 CLI
默认模式: heuristic
LLM 模式: hybrid，可选开启
Embedding: 默认关闭
输入格式: Markdown first
输出: dist/wiki-o
正文: 不覆盖，不重写
分类: 核心 type 固定，group 可配置
索引生成: 程序确定性渲染，LLM 只做页面画像
```

这套默认值最稳，最容易跨平台，也最容易给 leader 解释：先做一层低风险的 agent 导航索引，不急着替换现有系统。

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
