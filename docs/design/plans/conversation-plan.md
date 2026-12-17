# 对话日志模块计划书（conversation-plan.md）

> **基线**：`docs/prd/PROJECT_SPEC_V2.md` §5（`conversation:*` 权限码）、§5.6（审计 module 含 conversation）；`docs/PROJECT_SPEC.md`；`app/docs/07-对话日志.md`；前端既有 API 契约 `app/src/services/api/conversation.ts` 与类型 `app/src/services/types/conversation.ts`。
> **文档定位**：只写设计文档（架构设计 / UI 设计 / 数据库设计），**不编写代码**。
> **关联**：授权机制见 [rbac-plan.md](rbac-plan.md)；数据被 [dashboard-plan.md](dashboard-plan.md)、[analytics-plan.md](analytics-plan.md) 聚合读取。

**Goal:** 对话日志：会话列表（搜索/筛选/分页）、会话详情与轮次、单轮执行链路（Trace 步骤）、会话标注（满意度/评分/标签/备注）、会话导出（JSON/TXT）；后端模块 `src/modules/conversation` 为 **V2 待建**（前端已有接口契约与 Mock），本计划书先确定其数据模型与接口。

**Architecture:** 前后端分离。后端新建 `src/modules/conversation`（五件套），4 张核心表：`conversations / conversation_turns / turn_trace_steps / conversation_annotations`；API 层挂 `require_permission("conversation:list")`（导出 `conversation:export`）；日志类数据**只读**（不提供删除接口），读放开不做归属裁剪。

**Tech Stack:** React 19 / TypeScript / Vite 7 / React Router v7 / Shadcn UI (Radix) / Tailwind CSS v4 / lucide-react；FastAPI / SQLAlchemy 2.0 async / Pydantic v2 / Alembic。

**Spec:** `docs/prd/PROJECT_SPEC_V2.md`

## 全局约束（Global Constraints）

- 前后端分离，非单体；前端仅 PC Web；统一 `/api/v1` 前缀、`ResponseSchema`、`PageResult`、`BizException`。
- 权限码：`conversation:list`（列表/详情/轮次/Trace/标注查看）、`conversation:export`（导出）；精确匹配。
- 两层授权（方案 A）：对话日志为**只读**模块，无资源实例写接口 → 不做归属（owner）校验；读接口只看权限码。
- 会话数据由运行时（Agent 对话执行）写入；用户侧不可编辑/删除会话内容。会话标注在页面上的编辑入口按 `conversation:list` 控制（V2 标注写接口见 §2.2 说明）。
- 本计划书只产出文档，不写代码。

## 审查重点（Review Focus）

- 权限码错配：有 `conversation:list` 无 `conversation:export` 的用户调用导出 → `40301`；`viewer` 有 `conversation:list` 但无 `conversation:export`（内置角色见 rbac-plan）→ 可看列表/详情、不可导出。
- 读放开：所有持 `conversation:list` 的用户可查看**全部**会话（不按 `user_id`/`created_by` 裁剪）——日志定位为全局审计/排障视图。
- 导出：`format=json|txt` 非法值返回业务校验错误；大数据量导出须设上限（如单会话最大轮次/默认全量），避免超时。
- 关联删除：会话所属 Agent 被删除 → `conversations.agent_id` 置 NULL（`ON DELETE SET NULL`），`agent_name` 快照字段保留展示；删除会话/轮次 → Trace 步骤、标注级联删除。
- Trace 缺失：某轮无 trace 数据时 `trace` 返回 null，前端正常展示「无执行链路」而非报错。
- 敏感内容：会话正文可能含用户输入，导出/列表接口仅对持权限码者可见；不写日志明文。
- 索引：`conversations.started_at`、`agent_id`、`status`、`user_id`，`conversation_turns.conversation_id`，`turn_trace_steps.turn_id` —— 支撑工作台/统计聚合与列表筛选。

---

## 1. 模块概述

| 项 | 内容 |
|---|---|
| 负责 | 会话列表/详情、轮次列表、Trace 链路、会话标注、会话导出 |
| 后端模块 | `src/modules/conversation`（**待建**；前端契约已存在） |
| 前端路由 | `/conversations`、`/conversations/:id` |
| 权限码 | `conversation:list`、`conversation:export` |
| 数据产生方 | Agent 运行时对话执行（V1 运行时已有会话概念，后端持久化表本期定型） |
| PRD 条款 | §5.2、§5.3、§5.6（module 含 conversation） |

---

## 2. 架构设计

### 2.1 后端架构

```
src/modules/conversation/
├── api.py        # /api/v1/conversations、/api/v1/turns；挂 get_current_user + require_permission
├── service.py    # 列表/详情/轮次/Trace/标注/导出
├── repository.py # Conversation / ConversationTurn / TurnTraceStep / ConversationAnnotation 数据访问
├── model.py      # ORM：4 张表
└── schema.py     # Pydantic v2：ConversationRead/Detail、ConversationTurnRead、TurnTraceRead、TraceStepRead、AnnotationRead、ExportQuery
```

- 路由前缀：`/api/v1/conversations`、`/api/v1/turns`。
- 列表查询返回摘要字段；详情返回会话 + 标注；轮次列表单独分页；Trace 按轮次单独查询（详情页按需加载）。
- 导出：服务端按 `format` 生成 `application/json` 或 `text/plain` 附件（`Content-Disposition: attachment`）。

### 2.2 接口清单

| 方法 | 路径 | 说明 | V2 鉴权 | 响应 data |
|---|---|---|---|---|
| GET | `/api/v1/conversations` | 会话列表（`page/page_size/keyword/agent_id/status/satisfaction/start/end`） | `conversation:list` | `PageResult<ConversationRead>` |
| GET | `/api/v1/conversations/{id}` | 会话详情（含标注） | `conversation:list` | `ConversationDetail{ ...会话字段, annotation? }` |
| GET | `/api/v1/conversations/{id}/turns` | 轮次列表 | `conversation:list` | `ConversationTurnRead[]` |
| GET | `/api/v1/turns/{turn_id}/trace` | 单轮 Trace 链路 | `conversation:list` | `TurnTraceRead{ steps[], input_tokens, output_tokens, total_duration, model }` |
| GET | `/api/v1/conversations/{id}/export` | 导出（`?format=json|txt`） | `conversation:export` | 文件流（非 `ResponseSchema`） |

> 列表筛选参数：`page/page_size/keyword` 为既有分页参数，`agent_id/status/satisfaction/start/end` 为 V2 扩展筛选参数。
> Trace 响应契约：V2 统一为 `TurnTraceRead`（对应前端类型 `TurnTrace`）；**现状前端** `services/api/conversation.ts` 的 `getTraceSteps(turnId)` 与 Mock 返回 `TraceStep[]`，属 V2 前端 service/类型改造点（见 §2.4）。
> 会话标注（`ConversationAnnotation`）：V2 页面为只读展示；如后续开放标注编辑，新增 `PUT /api/v1/conversations/{id}/annotation`（`conversation:list` + 登录），本期不实现。

**字段映射（前端类型 ← 响应）**

| 前端（camelCase） | 响应字段（snake_case） |
|---|---|
| `id` | `id`（字符串化 id 或整数，前端按现有契约处理） |
| `agentId / agentName` | `agent_id / agent_name` |
| `userId` | `user_id` |
| `status` | `status`（`active/completed/error`） |
| `turnCount / totalTokens / totalCost / totalDuration` | `turn_count / total_tokens / total_cost / total_duration` |
| `satisfaction` | `satisfaction`（`positive/negative/null`） |
| `startedAt / endedAt` | `started_at / ended_at` |
| `turns` | `turns`（详情/轮次）；轮次时间 `timestamp` ← `created_at` |
| `trace.inputTokens / outputTokens / totalDuration / model / steps` | `input_tokens / output_tokens / total_duration / model / steps`（`GET /turns/{turn_id}/trace` 返回） |
| `traceStep.type / name / duration / detail` | `type / name / duration / detail` |
| `annotation.rating / tags / notes / annotatedBy / annotatedAt` | `rating / tags / notes / annotated_by / annotated_at` |

### 2.3 错误码

| 业务码 | message | 触发 |
|---|---|---|
| `46001`（规划） | 会话不存在 | 详情/轮次/Trace/导出查不到会话（由模块定义，具体码实施时落在 46xxx 段） |
| `46002`（规划） | 轮次不存在 | Trace 查询查不到轮次 |
| `46003`（规划） | 不支持的导出格式 | `format` 非 `json/txt` |
| `40301` | 无权限 | 缺 `conversation:list` / `conversation:export` |

### 2.4 前端架构

| 文件 | 说明 |
|---|---|
| `app/src/pages/conversations/ConversationList.tsx` | 会话列表：搜索（关键词/用户/Agent）、状态/满意度筛选、时间范围、分页 |
| `app/src/pages/conversations/ConversationDetail.tsx` | 会话详情：轮次对话流、Trace 抽屉/面板、标注面板、导出按钮 |
| `app/src/services/api/conversation.ts` | `getConversations/getConversation/getTurns/getTurnTrace/exportConversation`（已存在） |
| `app/src/services/conversation.ts` | Mock/API 切换 |
| `app/src/services/types/conversation.ts` | 类型（已存在） |
| `app/src/App.tsx` | 路由 `/conversations`、`/conversations/:id` |

- 权限显隐：「对话日志」菜单需 `conversation:list`；「导出」按钮需 `conversation:export`；无 `conversation:list` 直接访问路由 → 403 页。
- 导出：按当前会话调用 `GET /conversations/{id}/export?format=json|txt`，浏览器下载。
- **前端改造点**：`services/api/conversation.ts` 的 `getTraceSteps` 返回类型由 `TraceStep[]` 改为 `TurnTrace`（对应 `TurnTraceRead`），Mock 数据同步；轮次 `timestamp` 按 `created_at` 映射。

---

## 3. UI 设计（页面设计）

### 3.1 静态原型与设计规范

- 静态原型：`docs/ui/v7_conversations.html`（会话列表 / 会话详情（轮次 + Trace 链路）/ 标注面板）。
- 设计规范：`docs/design/ui/ChenguangAgentDesign.md`；页面说明：`app/docs/07-对话日志.md`。

### 3.2 页面清单

| 路由 | 页面 | 要点 |
|---|---|---|
| `/conversations` | 会话列表 | 搜索、Agent/状态/满意度筛选、时间范围、分页；列：会话 ID、Agent、用户、状态、轮次、Token、成本、满意度、开始时间 |
| `/conversations/:id` | 会话详情 | 左侧轮次对话流（user/assistant 气泡），点击 assistant 轮次展开 Trace 面板；右侧标注面板（评分/标签/备注/标注人）；顶部导出 |

### 3.3 会话列表线框（`/conversations`）

```
┌──────────────────────────────────────────────────────────────┐
│ 对话日志                                                     │
│ [搜索会话ID/用户/Agent____] [Agent ▼] [状态 ▼] [满意度 ▼] [时间]│
├──────────────────────────────────────────────────────────────┤
│ 会话ID    Agent     用户  状态      轮次 Token   成本  满意度  │
│ conv-1024 客服助手  张三  已完成 ●  4    1,280  ¥0.12  👍    │
│ conv-1023 分析师    李四  异常 ●    2    640    ¥0.05  –     │
├──────────────────────────────────────────────────────────────┤
│ 共 N 条                                          < 1 2 >   │
└──────────────────────────────────────────────────────────────┘
```

### 3.4 会话详情线框（`/conversations/:id`）

```
┌──────────────────────────────────────────────────────────────────────┐
│ 会话 conv-1024 · 客服助手 · 已完成       [导出 JSON ▼] [导出 TXT]     │
├───────────────────────────────────────────────┬──────────────────────┤
│ 👤 用户：帮我查一下订单状态                    │ 标注                  │
│ 🤖 助手：您的订单已发货…                      │ 满意度：👍 正面       │
│    └ [查看 Trace ▸]                          │ 评分：★★★★☆          │
│ 👤 用户：什么时候到？                          │ 标签：响应及时 / 准确  │
│ 🤖 助手：预计明天送达…                        │ 备注：…               │
│    └ [查看 Trace ▾]                          │ 标注人：admin         │
│ ┌─ Trace 链路 ─────────────────────────────┐ │ 时间：今天 14:20      │
│ │ receive → retrieval → prompt_build →      │ │                      │
│ │ llm_call → response   | 输入 820 / 输出  │ │                      │
│ │ 460 tokens | 1,240ms | gpt-4o            │ │                      │
│ └───────────────────────────────────────────┘ │                      │
└───────────────────────────────────────────────┴──────────────────────┘
```

- Trace 步骤类型：`receive / retrieval / tool_call / prompt_build / llm_call / response`；每步显示名称、耗时、detail（可展开 JSON）。
- 权限：无 `conversation:export` 时导出按钮不渲染；`viewer` 可查看全部会话、Trace 与标注（只读）。

---

## 4. 数据库设计

### 4.1 概念模型（类图）

```mermaid
classDiagram
    class Conversation {
        +bigint id
        +bigint agent_id
        +string agent_name
        +bigint user_id
        +string status
        +int turn_count
        +int total_tokens
        +decimal total_cost
        +int total_duration
        +string satisfaction
        +datetime started_at
        +datetime ended_at
    }
    class ConversationTurn {
        +bigint id
        +bigint conversation_id
        +string role
        +text content
        +int input_tokens
        +int output_tokens
        +int total_duration
        +string model
        +datetime created_at
    }
    class TurnTraceStep {
        +bigint id
        +bigint turn_id
        +int step_index
        +string type
        +string name
        +int duration
        +json detail
    }
    class ConversationAnnotation {
        +bigint id
        +bigint conversation_id
        +int rating
        +json tags
        +string notes
        +string annotated_by
        +datetime annotated_at
    }
    class Agent {
        +bigint id
        +string name
    }
    class User {
        +bigint id
        +string username
    }

    Conversation "1" -- "*" ConversationTurn : 轮次
    ConversationTurn "1" -- "*" TurnTraceStep : 执行步骤
    Conversation "1" -- "0..1" ConversationAnnotation : 标注
    Conversation "*" -- "0..1" Agent : agent_id
    Conversation "*" -- "0..1" User : user_id
```

### 4.2 物理模型（ER 模型）

```mermaid
erDiagram
    conversations ||--o{ conversation_turns : "conversation_id, ON DELETE CASCADE"
    conversation_turns ||--o{ turn_trace_steps : "turn_id, ON DELETE CASCADE"
    conversations ||--o| conversation_annotations : "conversation_id, ON DELETE CASCADE"
    agents |o--o{ conversations : "agent_id, ON DELETE SET NULL"
    users |o--o{ conversations : "user_id, ON DELETE SET NULL"

    conversations {
        bigint id PK
        bigint agent_id FK "可空，SET NULL"
        varchar agent_name "快照，VARCHAR(200)"
        bigint user_id FK "可空，SET NULL"
        varchar status "active/completed/error"
        int turn_count
        int total_tokens
        decimal total_cost "NUMERIC(12,6)"
        int total_duration "毫秒"
        varchar satisfaction "positive/negative/NULL"
        datetime started_at "INDEX"
        datetime ended_at
        datetime created_at
        datetime updated_at
    }
    conversation_turns {
        bigint id PK
        bigint conversation_id FK "ON DELETE CASCADE"
        varchar role "user/assistant"
        text content
        int input_tokens
        int output_tokens
        int total_duration "毫秒，Trace 汇总"
        varchar model "Trace 模型标识"
        datetime created_at "轮次时间"
        datetime updated_at
    }
    turn_trace_steps {
        bigint id PK
        bigint turn_id FK "ON DELETE CASCADE"
        int step_index "步骤顺序"
        varchar type "receive/retrieval/tool_call/prompt_build/llm_call/response"
        varchar name "步骤名称"
        int duration "毫秒"
        json detail "步骤详情（检索结果/工具入参出参等）"
        datetime created_at
        datetime updated_at
    }
    conversation_annotations {
        bigint id PK
        bigint conversation_id FK,UK "ON DELETE CASCADE，一会话一标注"
        int rating "1-5"
        json tags "标签数组"
        text notes "备注"
        varchar annotated_by "标注人用户名"
        datetime annotated_at
        datetime created_at
        datetime updated_at
    }
```

### 4.3 表结构说明

**conversations（会话主表）**

| 字段 | 类型 | 约束 | 默认 | 说明 |
|---|---|---|---|---|
| `id` | BIGINT | PK, AUTO_INCREMENT | – | 主键 |
| `agent_id` | BIGINT | NULL, FK → agents.id (SET NULL), INDEX | – | 所属 Agent（Agent 删除后保留快照） |
| `agent_name` | VARCHAR(200) | NOT NULL | – | Agent 名称快照（列表展示，避免 JOIN 丢失） |
| `user_id` | BIGINT | NULL, FK → users.id (SET NULL), INDEX | – | 发起用户 |
| `status` | VARCHAR(20) | NOT NULL, INDEX | `active` | `active` / `completed` / `error` |
| `turn_count` | INT | NOT NULL | 0 | 轮次数 |
| `total_tokens` | INT | NOT NULL | 0 | 总 Token（输入+输出） |
| `total_cost` | NUMERIC(12,6) | NOT NULL | 0 | 总成本（元） |
| `total_duration` | INT | NOT NULL | 0 | 总耗时（ms） |
| `satisfaction` | VARCHAR(20) | NULL, INDEX | NULL | `positive` / `negative` / NULL |
| `started_at` | DATETIME | NOT NULL, INDEX | – | 开始时间 |
| `ended_at` | DATETIME | NULL | – | 结束时间 |
| `created_at` / `updated_at` | DATETIME | NOT NULL | – | 时间戳 |

**conversation_turns（会话轮次）**

| 字段 | 类型 | 约束 | 默认 | 说明 |
|---|---|---|---|---|
| `id` | BIGINT | PK | – | 主键 |
| `conversation_id` | BIGINT | NOT NULL, FK → conversations.id (CASCADE), INDEX | – | 所属会话 |
| `role` | VARCHAR(20) | NOT NULL | – | `user` / `assistant` |
| `content` | TEXT | NOT NULL | – | 消息内容 |
| `input_tokens` | INT | NOT NULL | 0 | 输入 Token（assistant 轮，来自 Trace 汇总） |
| `output_tokens` | INT | NOT NULL | 0 | 输出 Token |
| `total_duration` | INT | NOT NULL | 0 | 轮次耗时（ms） |
| `model` | VARCHAR(100) | NULL | – | 使用的模型标识 |
| `created_at` / `updated_at` | DATETIME | NOT NULL | – | 时间戳（`created_at` 即轮次时间 `timestamp`） |

**turn_trace_steps（执行链路步骤）**

| 字段 | 类型 | 约束 | 默认 | 说明 |
|---|---|---|---|---|
| `id` | BIGINT | PK | – | 主键 |
| `turn_id` | BIGINT | NOT NULL, FK → conversation_turns.id (CASCADE), INDEX | – | 所属轮次 |
| `step_index` | INT | NOT NULL | – | 步骤顺序（0 起） |
| `type` | VARCHAR(30) | NOT NULL | – | `receive/retrieval/tool_call/prompt_build/llm_call/response` |
| `name` | VARCHAR(100) | NOT NULL | – | 步骤名称 |
| `duration` | INT | NOT NULL | 0 | 耗时（ms） |
| `detail` | JSON | NULL | – | 步骤详情（检索结果、工具入参/出参、模型参数等） |
| `created_at` / `updated_at` | DATETIME | NOT NULL | – | 时间戳 |

**conversation_annotations（会话标注）**

| 字段 | 类型 | 约束 | 默认 | 说明 |
|---|---|---|---|---|
| `id` | BIGINT | PK | – | 主键 |
| `conversation_id` | BIGINT | NOT NULL, UNIQUE, FK → conversations.id (CASCADE) | – | 所属会话（1:1） |
| `rating` | INT | NOT NULL | – | 评分 1–5 |
| `tags` | JSON | NULL | – | 标签数组 |
| `notes` | TEXT | NULL | – | 备注 |
| `annotated_by` | VARCHAR(100) | NULL | – | 标注人用户名 |
| `annotated_at` | DATETIME | NULL | – | 标注时间 |
| `created_at` / `updated_at` | DATETIME | NOT NULL | – | 时间戳 |

### 4.4 V2 迁移

1. 新建上述 4 张表（Alembic 新迁移；V1 后端无这些表，前端为 Mock）。
2. 索引：`conversations(started_at)`、`(agent_id)`、`(status)`、`(user_id)`；`conversation_turns(conversation_id)`；`turn_trace_steps(turn_id)`；`conversation_annotations(conversation_id)` UNIQUE。
3. 权限拦截：列表/详情/轮次/Trace 挂 `conversation:list`；导出挂 `conversation:export`。
4. 审计：module 枚举含 `conversation`；本模块只读无写审计；会话删除（若后续管理操作）写 `audit_logs`。
5. 工作台/统计：dashboard-plan、analytics-plan 从本模块表读取聚合。

---

## 5. 实施任务（无代码）

- [ ] **Task 1 — 数据模型**：新建 4 张表 + 索引/约束迁移。
- [ ] **Task 2 — 后端接口**：实现 5 个只读接口（列表/详情/轮次/Trace/导出）与分页筛选，挂 `require_permission`。
- [ ] **Task 3 — 导出**：`format=json|txt` 生成附件流；非法格式返回业务错误；加导出量上限。
- [ ] **Task 4 — 前端对接**：确认 `services/api/conversation.ts` 字段映射；列表筛选 + 详情 Trace 面板 + 标注面板 + 导出按钮按 `conversation:export` 显隐。
- [ ] **Task 5 — 权限回归**：按 §6 验收。

---

## 6. 验收标准

- [ ] 匿名访问 `/conversations` → 401；`viewer` / `operator` 持 `conversation:list` 可查看全部会话、轮次、Trace、标注。
- [ ] 无 `conversation:export` 的用户调用 `GET /conversations/{id}/export` → 40301；前端导出按钮不显示。
- [ ] `format=json` 返回合法 JSON 文件；`format=txt` 返回可读文本；非法格式返回业务错误。
- [ ] 某轮无 Trace 时详情/轮次接口 `trace` 为 null，前端正常展示。
- [ ] 删除 Agent 后会话列表仍显示 `agent_name` 快照，`agent_id` 为 NULL。
- [ ] 会话列表/详情字段与前端类型 `Conversation / ConversationTurn / TurnTrace / TraceStep / ConversationAnnotation` 映射一致；`GET /turns/{turn_id}/trace` 返回 `TurnTraceRead` 结构（含 `steps`、`input_tokens`、`output_tokens`、`total_duration`、`model`）；轮次 `timestamp` ← `created_at`。
