# wiki-o

`wiki-o` 是一个面向开发知识库的 **Agent 导航 Wiki 生成器**。

它的目标不是把旧文档重新总结成一堆漂亮文章，而是把已有 Markdown Wiki / 开发文档整理成更适合 agent 检索和使用的结构化入口：全局索引、领域索引、关键词索引、报错索引、任务索引和质量报告。

当前版本是本地 CLI 工具，支持 Windows 和 Linux 原生运行，不依赖 Docker、WSL、数据库或后台服务。

## 这个项目解决什么问题

很多开发 Wiki 的问题不是“没有搜索”，而是内容组织不适合 agent 查：

- 目录不清楚，不知道从哪里进入。
- 一个页面混合语法、报错、规范、流程和示例。
- 同类问题散落在多个文件里。
- RAG 能召回相关片段，但 agent 很难判断哪个文件才是正确入口。
- reference 检索依赖目录和标题，Wiki 一乱就很难命中。

`wiki-o` 做的是在原始 Wiki 上方生成一层 **导航索引层**，让 agent 先判断“应该去哪看”，再读取具体 Markdown。

推荐查询顺序是：

```text
agent-index/routes.json
  -> wiki/index.md 或 wiki/<domain>/index.md
  -> 目标 Markdown 文档
  -> 现有 RAG
  -> Git/code BFS
```

## 它做了什么

输入：

```text
一批 Markdown 开发文档 / 旧 Wiki
```

输出：

```text
output/
  wiki/
    index.md                 # 全局入口索引
    errors/index.md           # 报错类索引
    syntax/index.md           # 语法类索引
    workflows/index.md        # 流程/任务类索引
    ...

  agent-index/
    routes.json               # agent 路由索引
    keywords.json             # 关键词到文档路径的索引
    errors.json               # 报错专用索引
    tasks.json                # 任务/流程专用索引
    source-map.json           # 原始文档画像和来源映射
    run-metadata.json          # 本次构建实际使用的 profiler、LLM 调用次数和失败信息

  reports/
    quality-report.md         # 低置信度、弱页面等质量报告
```

默认情况下，`wiki-o` **不会修改你的原始 Markdown 文件**，只会在输出目录生成索引和报告。

## 它是怎么做的

当前流程是：

```text
1. 扫描 Markdown 文件
   读取 source 目录下的 .md 文件。

2. 解析文档结构
   提取标题、章节、链接、代码块、正文内容。

3. 生成页面画像
   判断这个页面更像报错、语法、规范、流程、示例，还是未知类型。
   同时提取关键词、报错模式、适用场景和摘要。

4. 生成 agent 路由
   把页面画像转换成 agent 可使用的 route。
   例如：
   - 报错 `Variable "user" is not defined` -> `template-runtime.md`
   - 任务 `Add Page Workflow` -> `add-page.md`

5. 渲染索引文件
   生成给人看的 Markdown index，也生成给 skill/MCP 读取的 JSON index。

6. 输出质量报告
   标记低置信度页面、弱页面、需要人工 review 的内容。
```

## 运行环境

要求：

- Python 3.11+
- Windows 或 Linux
- 不需要 Docker
- 不需要 WSL
- 不需要数据库

## 快速开始

在项目根目录执行。

PowerShell：

```powershell
$env:PYTHONPATH="src"
python -m wiki_o.cli build --source tests\fixtures\sample_wiki --output .tmp\sample-output
```

Linux / macOS：

```bash
PYTHONPATH=src python -m wiki_o.cli build --source tests/fixtures/sample_wiki --output .tmp/sample-output
```

运行后查看：

```text
.tmp/sample-output/wiki/index.md
.tmp/sample-output/agent-index/routes.json
.tmp/sample-output/agent-index/run-metadata.json
.tmp/sample-output/reports/quality-report.md
```

CLI 结束时也会打印实际使用的 profiler，例如：

```text
Profiler: llm, LLM calls: 12, failures: 0
```

## 整理你自己的 Wiki

假设你的旧 Wiki 在：

```text
E:\Code\your-old-wiki
```

你希望输出到：

```text
E:\Code\wiki-output
```

PowerShell：

```powershell
$env:PYTHONPATH="src"
python -m wiki_o.cli build --source E:\Code\your-old-wiki --output E:\Code\wiki-output
```

Linux：

```bash
PYTHONPATH=src python -m wiki_o.cli build --source /path/to/old-wiki --output /path/to/wiki-output
```

## 使用模型增强画像

默认模式是 auto：如果 `.env` 里有完整模型配置，就调用模型生成页面画像；如果没有模型配置，就回退到本地规则，不阻塞构建。

如果你要使用 OpenAI-compatible 中转服务或 DeepSeek-compatible endpoint，复制 `.env.example`：

```powershell
Copy-Item .env.example .env
```

填入：

```env
WIKIO_LLM_PROVIDER=openai_compatible
WIKIO_LLM_BASE_URL=https://your-relay.example.com/v1
WIKIO_LLM_API_KEY=你的apikey
WIKIO_LLM_MODEL=deepseek-chat
WIKIO_LLM_JSON_MODE=true
```

然后运行 auto 模式：

```powershell
$env:PYTHONPATH="src"
python -m wiki_o.cli build --source E:\Code\your-old-wiki --output E:\Code\wiki-output --env-file .env --profile-mode auto
```

说明：

- `auto`：有完整模型配置时调用模型，没有配置时回退规则。
- `heuristic`：只用规则，不调用模型。
- `llm`：使用模型生成页面画像。
- `hybrid`：规则先提取信号，再用模型补充分类型、关键词、摘要等。
- 如果模型配置缺失，当前实现会回退到 heuristic，不阻塞本地构建。

## 输出文件怎么用

### `wiki/index.md`

给人和 agent 看的全局入口，例如：

```markdown
## 如果你遇到报错
- Variable "user" is not defined -> `template-runtime.md`

## 如果你要开发功能
- Add Page Workflow -> `add-page.md`
```

### `wiki/<domain>/index.md`

领域索引，例如：

```text
wiki/errors/index.md
wiki/workflows/index.md
```

用于二级路由。

### `agent-index/routes.json`

给 skill / MCP / agent 工具读取的主路由索引。

### `agent-index/keywords.json`

关键词到目标文档的映射，适合做轻量精确查找。

### `agent-index/errors.json`

报错类问题专用索引。

### `agent-index/tasks.json`

流程/任务类问题专用索引。

### `agent-index/source-map.json`

每个原始文档的画像信息，包括类型、关键词、置信度、是否需要 review。

### `agent-index/run-metadata.json`

本次构建的运行元信息，用来确认到底是规则模式还是模型模式：

```json
{
  "requested_profile_mode": "auto",
  "profiler": "llm",
  "llm_calls": 12,
  "llm_failures": 0
}
```

### `reports/quality-report.md`

质量报告，用于人工检查：

- 哪些页面类型不明确。
- 哪些页面关键词不足。
- 哪些页面需要 review。

## 推荐接入现有 skill 的方式

你的 skill 可以保持很薄，不需要把复杂检索逻辑都写进去。

推荐逻辑：

```text
1. 先查 agent-index/routes.json
2. 如果命中明确 route，读取目标 Markdown
3. 如果结果不够，再读 wiki/<domain>/index.md
4. 如果还不够，再调用现有 RAG
5. 如果涉及代码实现，再走 Git/code BFS
```

这样 `wiki-o` 负责生成稳定导航层，现有 RAG/Git 检索负责补充上下文。

## 运行测试

```powershell
python -m unittest discover -s tests -v
```

当前测试覆盖：

- Markdown 解析
- 页面画像生成
- route 生成
- CLI build
- agent indexes 输出
- `.env` 配置读取
- OpenAI-compatible client 请求格式
- fake LLM profiler

## 当前限制

当前版本是 MVP：

- 主要支持 Markdown。
- 默认不重写原始正文。
- taxonomy/group 还没有完整 YAML 自定义能力。
- embedding/Ollama 还只是配置预留，没有进入主流程。
- duplicate/conflict 检测还没有实现。
- LLM 模式已接 adapter，但需要你补 API key 后再验证真实效果。

## 后续方向

建议后续迭代：

1. 支持 `wiki-o.yml` 配置 taxonomy、group、route override、pinned route。
2. 增加 duplicate/conflict/long-page 报告。
3. 增加 query eval，用真实 agent 查询样例评估命中率。
4. 支持基于 LLM 的页面拆分建议。
5. 将 `agent-index` 接入现有 skill 或 MCP。