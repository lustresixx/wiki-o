# Developer Navigation Wiki 方案设计报告

## 1. 一句话结论

我们不应该把目标定义成“让 LLM 把旧 Wiki 总结成新 Wiki”。更合适的目标是：

> 构建一个面向开发者和 coding agent 的 **开发知识导航 Wiki**：用 LLM 代替人工整理入口 index、目录 index、页面 metadata 和必要的页面拆分建议，让 agent 能沿着稳定的路由快速找到正确文档，而不是在混乱 Wiki 里盲搜。

第一版建议不要重写全部正文，也不要照搬 WeKnora 的 entity/concept Wiki 模型。更稳的 MVP 是：

1. 扫描现有 Wiki / Git docs。
2. 给每个页面生成 agent 可用的摘要、关键词、适用场景、问题入口。
3. 生成 root index 和各目录 index。
4. 输出重复、冲突、缺失、孤儿页面报告。
5. 让现有 skill 优先走这些 index，再 fallback 到 RAG / git BFS。

这样既保留当前投入，又能明显改善 agent 查找质量。

## 2. 背景和现状

当前已有一套 skill，背后连接公司内部 RAG 搜索和 Git 仓库。skill 的职责大致是告诉 agent：什么时候要查、怎么查、去哪查。例如：

- 遇到明确搜索词时调用 RAG。
- 遇到模糊结构性问题时去代码仓或 reference 里 BFS 查找。
- agentic 判断、迭代查询和最终综合交给本地 agent。

这个方向本身是合理的。问题不在“有没有搜索工具”，而在底层 Wiki 和文档形态不利于搜索：

- 目录乱：agent 不知道从哪个入口进入。
- 页面乱：一个页面混合语法、报错、规范、流程、示例。
- 内容乱：重复、过期、互相矛盾。
- 检索乱：RAG 召回片段相关但不可执行，reference 检索也因为目录和标题混乱命中不稳定。

因此，当前瓶颈不是搜索算法本身，而是知识组织层缺失。

## 3. 为什么不能直接照搬 WeKnora Wiki

WeKnora 当前 Wiki 模型主要面向通用文档知识整理：

```text
原始文档 -> LLM 抽取 entities/concepts -> chunk citation -> 生成实体页/概念页/summary 页
```

它适合将普通文档整理成百科式知识库，但你的场景是平台开发知识库，核心目标不同：

```text
旧 Wiki / 开发文档 -> agent 导航索引 -> 根据问题、报错、语法、规范定位具体 md
```

关键差异如下：

| 维度 | WeKnora 通用 Wiki | 本项目需要的开发导航 Wiki |
|---|---|---|
| 核心对象 | entity / concept / summary | error / syntax / convention / workflow / example / api_contract |
| 主要目标 | 自动整理知识页面 | 帮 agent 快速判断该去哪查 |
| 页面形态 | 百科式总结 | 操作手册 + 路由索引 |
| 入口方式 | 搜索、图谱、页面链接 | root index -> domain index -> target md |
| 风险点 | 概念抽错、长文漏召回、总结失真 | 路由分类错误、关键词覆盖不足 |
| 适用场景 | 通用知识库、业务文档 | 平台开发规范、报错排障、特殊语法、agent 检索 |

WeKnora 可借鉴的部分：

- source refs / chunk refs：每条整理结果应能追溯来源。
- 自动链接和目录生成：降低人工整理成本。
- 增量更新思想：原始文档变化时重新生成受影响的索引。
- LLM prompt 约束：禁止凭空生成，尽量基于原文。

不建议照搬的部分：

- 以 entity/concept 作为核心抽取对象。
- 大幅重写正文。
- 依赖 LLM 判断“重要概念”来组织开发知识。
- 生成自由结构的长篇 Markdown 页面。

## 4. 目标定义

### 4.1 目标

构建 `wiki-o`，作为一个离线/半离线的 Developer Navigation Wiki Builder。它的第一目标不是替代现有 skill，而是为 skill 和 agent 提供更好的知识入口。

目标产物包括：

```text
output/
  wiki/
    index.md                 # 全局入口 index
    errors/index.md           # 报错索引
    syntax/index.md           # 语法索引
    conventions/index.md      # 规范索引
    workflows/index.md        # 流程索引
    examples/index.md         # 示例索引

  agent-index/
    routes.json               # 查询意图到文档路径的路由表
    keywords.json             # 关键词/别名到文档路径
    errors.json               # 报错入口索引
    tasks.json                # 开发任务入口索引
    source-map.json           # 生成内容到原始来源的映射

  reports/
    quality-report.md         # 混乱度、重复、冲突、孤儿页报告
    duplicates.md             # 疑似重复页面
    conflicts.md              # 疑似冲突内容
    orphan-pages.md           # 未被任何 index 引用的页面
```

### 4.2 非目标

第一版不做：

- 不做完整在线知识库平台。
- 不替代当前 RAG / Git reference / skill。
- 不强制重写所有正文。
- 不做复杂权限、多人协作编辑、Web UI。
- 不追求一次性自动解决所有重复和冲突。
- 不大改 WeKnora。

### 4.3 成功标准

从 agent 使用角度衡量：

- agent 遇到报错时，能通过 index 在 1-2 跳内找到目标 md。
- agent 查询特殊语法时，能找到包含正确示例和常见错误的页面。
- agent 回答开发规范问题时，能给出来源路径。
- 旧 Wiki 中明显孤儿页面、重复页面能被报告出来。
- RAG 结果质量不佳时，agent 能 fallback 到结构化 index。

从人工维护角度衡量：

- root index 能替代人工维护的大入口文件。
- 每个目录 index 能说明“什么问题去哪个 md”。
- 新旧来源映射清楚，出错可追溯。
- 人工可以审查和修正生成结果，而不是面对一团 LLM 总结。

## 5. 核心设计原则

### 5.1 先导航，后重写

第一版优先生成 index 和 metadata，不优先改正文。原因：

- 正文大幅重写会引入事实失真。
- 当前痛点主要是 agent 找不到，不是每一页都不可读。
- index 生成更容易评估对错。
- 保留原文可以降低迁移风险。

### 5.2 index 是路由表，不是目录介绍

普通目录介绍：

```markdown
## 模板系统
这里包含模板变量、表达式和条件渲染相关内容。
```

agent 友好路由：

```markdown
## 模板相关问题
- 不知道变量怎么写 -> `syntax/template-variables.md`
- 报错 `Variable user is not defined` -> `errors/template-variable-undefined.md`
- 条件渲染不生效 -> `syntax/condition-rendering.md`
- 列表循环异常 -> `syntax/list-rendering.md`
```

最终 index 应按“用户/agent 会遇到的问题”组织，而不是按抽象主题美学组织。

### 5.3 页面要短，粒度要稳定

推荐粒度：

- 一个报错 = 一页。
- 一个语法点 = 一页。
- 一个开发流程 = 一页。
- 一个规范主题 = 一页。
- 一个示例场景 = 一页。

如果旧页面很长，第一版可以不拆正文，但应在报告中标记“建议拆分”。第二版再支持半自动拆分。

### 5.4 来源可追溯

每个 index 条目、metadata、生成页面都应保留来源：

```yaml
source:
  - old-wiki/template/runtime.md#变量上下文
```

LLM 的整理结果不能变成无来源的新真相。

### 5.5 给 agent 的信息要结构化

Markdown 给人看，JSON 给工具查。两者应该从同一份中间 metadata 生成，避免不一致。

## 6. 目标 Wiki 形态

### 6.1 全局入口 index

`wiki/index.md` 示例：

```markdown
# 平台开发知识入口

## 如果你遇到报错

- 模板变量未定义、`Variable "user" is not defined` -> `errors/template-variable-undefined.md`
- 权限校验失败、403、permission denied -> `errors/auth-permission-denied.md`
- 构建失败、依赖安装失败 -> `errors/build.md`

## 如果你要开发功能

- 新增页面 -> `workflows/add-page.md`
- 新增接口 -> `workflows/add-api.md`
- 新增自定义组件 -> `workflows/add-component.md`

## 如果你要查特殊语法

- 模板变量、`{{ }}`、context -> `syntax/template-variables.md`
- 条件渲染 -> `syntax/condition-rendering.md`
- 配置 schema -> `syntax/config-schema.md`

## 如果你要查开发规范

- 命名规范 -> `conventions/naming.md`
- 目录规范 -> `conventions/directory-layout.md`
- API 返回格式 -> `conventions/api-response.md`
```

### 6.2 分领域 index

`wiki/errors/index.md` 示例：

```markdown
# 报错索引

## 模板类报错

- `Variable "user" is not defined`
  - 看：`template-variable-undefined.md`
  - 关键词：`user is not defined`, `{{ user.name }}`, `context.user`, `模板变量未定义`
  - 适用：新版页面运行时、模板渲染

- `Invalid expression syntax`
  - 看：`template-invalid-expression.md`
  - 关键词：`表达式错误`, `syntax error`, `{{ if }}`
  - 适用：模板表达式、条件渲染

## 权限类报错

- `Permission denied` / `403`
  - 看：`auth-permission-denied.md`
  - 关键词：`permission`, `role`, `scope`, `403`
```

### 6.3 标准页面结构

报错页模板：

```markdown
---
id: errors/template-variable-undefined
type: error
title: Variable "user" is not defined
keywords:
  - user is not defined
  - "{{ user.name }}"
  - 模板变量未定义
applies_to:
  - template
  - runtime-v2
related:
  - syntax/template-variables
  - syntax/context-object
source:
  - old-wiki/template/runtime.md#变量上下文
---

# Variable "user" is not defined

## 什么时候看这个页面

当模板渲染时报 `Variable "user" is not defined`，或代码中使用了 `{{ user.name }}`。

## 现象

## 原因

## 修复步骤

## 错误写法

## 正确写法

## 相关页面

## 来源
```

语法页模板：

```markdown
---
id: syntax/template-variables
type: syntax
title: 模板变量语法
keywords:
  - 模板变量
  - context
  - "{{ }}"
source:
  - old-wiki/template/runtime.md
---

# 模板变量语法

## 什么时候看这个页面

## 用途

## 语法格式

## 参数说明

## 正确示例

## 常见错误

## 相关报错

## 来源
```

### 6.4 Agent JSON index

`agent-index/routes.json` 示例：

```json
{
  "routes": [
    {
      "intent": "error_lookup",
      "match": ["Variable user is not defined", "user 未定义", "{{ user.name }}"],
      "target": "wiki/errors/template-variable-undefined.md",
      "confidence": "high",
      "source": ["old-wiki/template/runtime.md#变量上下文"]
    },
    {
      "intent": "syntax_lookup",
      "match": ["模板变量", "context.user", "{{ }}"],
      "target": "wiki/syntax/template-variables.md",
      "confidence": "high",
      "source": ["old-wiki/template/runtime.md"]
    }
  ]
}
```

## 7. Pipeline 设计

### 7.1 输入

第一版输入可以是一个本地目录：

```text
input/
  old-wiki/**/*.md
  docs/**/*.md
```

每个文件被解析为：

```json
{
  "path": "old-wiki/template/runtime.md",
  "title": "模板运行时",
  "headings": [...],
  "sections": [...],
  "code_blocks": [...],
  "links": [...]
}
```

### 7.2 文档扫描

扫描阶段做确定性处理：

- 读取 Markdown 文件。
- 提取标题层级。
- 提取代码块语言和内容。
- 提取链接。
- 识别疑似错误信息。
- 识别关键词，如“报错”、“原因”、“解决”、“注意”、“示例”、“禁止”、“必须”。

### 7.3 页面画像生成

对每个页面或 section 调用 LLM，生成页面画像，不重写正文：

```json
{
  "path": "old-wiki/template/runtime.md",
  "suggested_type": "syntax",
  "title": "模板运行时变量上下文",
  "summary": "说明新版运行时中模板变量的访问方式。",
  "when_to_read": [
    "需要了解模板变量如何访问",
    "遇到 user/context 相关变量未定义问题"
  ],
  "keywords": ["模板变量", "context.user", "{{ user.name }}"],
  "related_errors": ["Variable user is not defined"],
  "related_tasks": ["编写模板页面", "迁移旧模板语法"],
  "confidence": "medium"
}
```

### 7.4 路由生成

将所有页面画像聚合后，再生成 root index 和 domain index。

关键规则：

- 每个 index 条目必须指向真实存在的 md。
- 一个目标页面可以被多个问题入口引用。
- 优先使用具体问题、报错文本、开发任务作为入口。
- 不确定的条目放入 `needs-review`。

### 7.5 质量报告

生成报告：

- orphan pages：没有被任何 index 引用的页面。
- duplicate candidates：标题、关键词、摘要相似的页面。
- conflict candidates：同一语法/配置/错误存在不同说法。
- long pages：超过阈值、建议拆分的页面。
- weak pages：缺少示例、缺少修复步骤、缺少来源的页面。

### 7.6 输出

输出 Markdown 和 JSON：

```text
output/wiki/**/*.md
output/agent-index/*.json
output/reports/*.md
```

第一版默认不覆盖原始文件。

## 8. 与现有 skill 的关系

当前 skill 不需要推翻。建议改成优先级链路：

```text
1. 先读 output/wiki/index.md 或 agent-index/routes.json
2. 如果命中明确 target，读取 target md
3. 如果 target 信息不足，再查 reference / Git 仓
4. 如果仍不足，再走 RAG
5. 涉及实现细节时，再 BFS / code search 验证
```

也就是：

```text
结构化导航索引 > reference 精确文件 > RAG 语义召回 > Git/code BFS
```

这样 skill 仍然保持薄，不承载复杂检索平台逻辑。

## 9. 与未来云端化 / MCP 的关系

当前 `wiki-o` 可以先做离线工具。后续如果资源允许，可以把能力迁移到云端：

```text
Agent
  ↓
Skill / MCP
  ↓
Knowledge Search Service
  ↓
agent-index / wiki / vector db / git docs
```

当前离线产物不会浪费，因为：

- `agent-index/*.json` 可以直接被服务端加载。
- `wiki/**/*.md` 可以进入 Git 仓库。
- `source-map.json` 可以用于审计和增量更新。
- routes/keywords/errors/tasks 索引可以成为 MCP search tools 的数据源。

## 10. 分阶段路线

### 阶段 1：Navigation MVP

目标：不重写正文，只生成导航和报告。

交付：

- 文档扫描器。
- 页面画像 JSON。
- root index。
- domain indexes。
- routes/keywords JSON。
- quality report。

### 阶段 2：页面标准化建议

目标：发现并建议页面拆分/重组。

交付：

- long page split suggestions。
- duplicate merge suggestions。
- conflict candidates。
- 每类页面模板建议。

### 阶段 3：可选正文整理

目标：在人工确认后，半自动生成新页面。

交付：

- 从旧页面 section 生成标准 error/syntax/workflow 页面。
- 保留 source refs。
- 生成迁移映射。

### 阶段 4：闭环优化

目标：根据 agent 查询失败案例优化 index。

交付：

- query log ingest。
- missing route report。
- alias/keyword 自动补充。
- 检索评估集。

## 11. 风险和缓解

### 风险 1：LLM 分类错误

缓解：

- 第一版只生成建议和 index，不覆盖原文。
- 每条 index 带 source。
- 低置信度条目标记 `needs-review`。

### 风险 2：生成 index 看起来合理但 agent 不好用

缓解：

- index 必须按“问题入口”写。
- 用真实 agent 查询样例测试。
- 评估 1-2 跳命中率。

### 风险 3：重复/冲突自动合并导致错误

缓解：

- 第一版只报告，不自动合并。
- 冲突内容进入 `reports/conflicts.md`。

### 风险 4：旧 Wiki 太乱导致 LLM 画像质量差

缓解：

- 先做确定性解析：标题、代码块、错误文本、链接。
- LLM 只做分类和摘要，不负责凭空补全。
- 对低质量页面输出 weak page report。

### 风险 5：维护成本变高

缓解：

- 所有生成物可重复生成。
- 原始文件不覆盖。
- 允许人工在配置里 pin/fix 路由。

## 12. Leader 讲解版本摘要

当前不是单纯缺一个搜索工具，而是知识库本身缺少适合 agent 使用的导航结构。RAG 可以召回相关内容，但很难保证 agent 快速找到“应该读哪个文件、按哪个步骤做”。

我们建议做一个轻量的 Developer Navigation Wiki Builder。它不替代现有 RAG、Git 仓和 skill，而是在它们前面生成一层结构化导航：全局 index、目录 index、关键词索引、错误索引、任务索引和来源映射。

第一版不大规模重写正文，避免 LLM 总结失真。它主要让 LLM 代替人工维护“什么问题去哪个 md”的导航工作，并输出质量报告帮助我们发现重复、冲突、过期和孤儿页面。

这条路线投入小、风险低、能复用现有 skill，并且未来可以平滑迁移到 MCP 或云端知识检索服务。
