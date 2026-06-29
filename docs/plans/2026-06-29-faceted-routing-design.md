# 多维知识路由设计

## 背景

当前 wiki-o 已经可以把旧 Markdown wiki 整理成 `routes.json`、`wiki/index.md`、领域索引和质量报告。问题是固定分类只有 `error / syntax / workflow / convention / api_contract` 等少数维度。当项目、DSL、报错体系变多时，单一分类会变成很长的列表，agent 需要在大量不相关条目里继续筛选。

## 目标

本次改造引入 facet-based routing，也就是多维知识路由。它不替代现有 routes，而是在每条 route 上增加结构化维度，让 agent 可以先按项目、领域、知识类型、DSL、场景缩小范围，再读取目标文档。

## 非目标

- 不重写原始 Markdown 正文。
- 不引入数据库、向量库、Docker 或 WSL。
- 不做完整知识图谱和实体关系推理。
- 不删除现有 `agent-index/routes.json`、`keywords.json`、`errors.json`、`tasks.json`。

## 数据模型

`PageProfile` 和 `RouteEntry` 增加以下字段：

```json
{
  "project_scope": ["common", "platform-admin"],
  "domain": "template",
  "knowledge_type": "error",
  "language_or_dsl": "template-dsl",
  "scenario": ["template-rendering", "variable-access"],
  "route_terms": ["user is not defined", "context.user"],
  "evidence": ["新版页面运行时中，模板变量不再全部注入到顶层作用域。"]
}
```

字段含义：

- `project_scope`: 适用项目。未知时使用 `common`。
- `domain`: 领域，例如 `template`、`permission`、`api`、`frontend`、`runtime`、`general`。
- `knowledge_type`: 知识类型，默认复用页面类型，例如 `error`、`syntax`、`workflow`。
- `language_or_dsl`: 特殊语言或 DSL，例如 `template-dsl`、`form-dsl`。未知时为空字符串。
- `scenario`: 场景标签，例如 `template-rendering`、`permission-check`。
- `route_terms`: agent 实际查询词。默认来自 `error_patterns + task_patterns + keywords`。
- `evidence`: 支撑标签判断的短原文片段。LLM 模式优先由模型提供；规则模式使用标题/摘要兜底。

## 输出结构

保留现有输出，并新增：

```text
agent-index/facets.json
agent-index/domains/<domain>.json
agent-index/projects/<project>.json
wiki/facets/index.md
```

`facets.json` 用于全局多维过滤，结构示例：

```json
{
  "facets": {
    "projects": ["common", "platform-admin"],
    "domains": ["template", "api"],
    "knowledge_types": ["error", "syntax"],
    "languages_or_dsls": ["template-dsl"],
    "scenarios": ["template-rendering"]
  },
  "routes": []
}
```

`domains/<domain>.json` 和 `projects/<project>.json` 是对同一批 routes 的分片，不复制正文，只用于减少 agent 检索范围。

## LLM 行为

LLM prompt 从“判断页面类型”升级为“生成页面画像和多维标签”。模型返回 JSON 需要包含新增 facet 字段。规则模式仍可运行，但只做保守兜底：

- 从路径和标题推断 `domain`。
- 从 page type 推断 `knowledge_type`。
- 默认 `project_scope = ["common"]`。
- 从代码块语言、标题关键词推断 `language_or_dsl`。
- 用标题/heading 生成基础 `scenario` 和 `evidence`。

## Agent 查询顺序

推荐 agent/skill 查询顺序：

1. 如果知道当前项目，先查 `agent-index/projects/<project>.json`。
2. 如果知道领域或 DSL，再查 `agent-index/domains/<domain>.json`。
3. 否则查 `agent-index/facets.json` 做多维过滤。
4. 仍然保留 `agent-index/routes.json` 作为兼容入口。
5. 命中目标文档后，再使用现有 RAG/Git BFS 补充上下文。

## 测试策略

- 单元测试 route JSON 包含 facet 字段。
- 单元测试生成 `facets.json`、`domains/*.json`、`projects/*.json`。
- 单元测试 LLM 返回 facet 字段时不会被规则覆盖。
- 单元测试规则模式下多项目/多 DSL 至少不会挤成只有一个长列表。
- 保持现有 22 个测试继续通过。
