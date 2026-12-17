# 数据统计模块计划书（analytics-plan.md）

> **基线**：`docs/prd/PROJECT_SPEC_V2.md` §5（`analytics:view` 权限码）；`docs/PROJECT_SPEC.md`；`app/docs/08-数据统计.md`；前端既有契约 `app/src/services/api/analytics.ts`、Mock 数据 `app/src/services/mock/data/analytics.ts`。
> **文档定位**：只写设计文档（架构设计 / UI 设计 / 数据库设计），**不编写代码**。
> **关联**：数据来源见 [conversation-plan.md](conversation-plan.md)；工作台口径见 [dashboard-plan.md](dashboard-plan.md)；授权机制见 [rbac-plan.md](rbac-plan.md)。

**Goal:** 数据统计：调用/用量统计（`/analytics`）、成本分析（`/analytics/costs`）、效果评估（`/analytics/evaluation`）与报表导出；后端模块 `src/modules/analytics` 为 **V2 待建**（前端已有接口契约与 Mock），本计划书确定其接口契约与聚合数据模型。

**Architecture:** 前后端分离。后端新建 `src/modules/analytics`（聚合只读模块，五件套，**不落独立业务表**，从 `conversations / conversation_turns / conversation_annotations` 聚合）；API 层统一挂 `require_permission("analytics:view")`；前端 `app/src/pages/analytics/*` + `app/src/services/{api,mock}/analytics.ts`。

**Tech Stack:** React 19 / TypeScript / Vite 7 / React Router v7 / Shadcn UI (Radix) / Tailwind CSS v4 / lucide-react；FastAPI / SQLAlchemy 2.0 async / Pydantic v2 / Alembic。

**Spec:** `docs/prd/PROJECT_SPEC_V2.md`

## 全局约束（Global Constraints）

- 前后端分离，非单体；前端仅 PC Web；统一 `/api/v1` 前缀、`ResponseSchema`、`BizException`。
- 权限码：`analytics:view`（**单一权限码**覆盖 usage / cost / evaluation / export 全部接口）；精确匹配。
- 两层授权（方案 A）：统计为只读聚合，**不做归属校验**；数据为全局视角，不按 `created_by` 裁剪。
- 路由前缀：`/api/v1/analytics`。
- 导出：`GET /analytics/{type}/export?format=...`，`type ∈ {usage, cost, evaluation}`，返回文件流（非 `ResponseSchema`）。
- 本计划书只产出文档，不写代码。

## 审查重点（Review Focus）

- 无 `analytics:view` 的用户访问任意 `/analytics/*`（含导出与页面）→ `40301` / 403 页；`viewer` 有 `analytics:view` 可查看全部统计。
- 数据为全局视角：任何持 `analytics:view` 的用户看到的是全平台聚合数据（不按创建者/用户裁剪）。
- 空数据：无会话/无标注时返回零值结构与空数组，图表显示空态而非报错或 `null` 解引用。
- 口径一致：`usage.overview.totalCalls`、`daily[].calls`、工作台 `today_calls`、成本/评估数必须来自同一数据源与同一自然日口径（Asia/Shanghai）；按天聚合使用 `conversations.started_at`。
- 导出参数非法：`type` 不在 `{usage, cost, evaluation}` 或 `format` 不支持 → 业务错误（非 500）；大数据量导出设上限。
- 统计性能：全部按时间窗过滤（默认近 7 天/近 30 天，由 `start/end` 参数控制），依赖 `conversations.started_at` 等索引，禁止全表扫描。
- 评估口径：满意度来自 `conversation_annotations`（rating/satisfaction）与 `conversations.satisfaction`，覆盖评分的分母为总会话数。
- 前端类型现状：`services/types/analytics.ts` 存在两套定义（旧 `AnalyticsOverview/DailyStats/...` 与实际 Mock 使用的 `UsageStats/CostStats/EvaluationStats`），V2 统一以 Mock 数据形状（`overview/daily/byAgent/byModel/byUser` 等）为 API 契约。

---

## 1. 模块概述

| 项 | 内容 |
|---|---|
| 负责 | 用量统计、成本分析、效果评估、报表导出 |
| 后端模块 | `src/modules/analytics`（**待建**；前端契约已存在） |
| 前端路由 | `/analytics`（用量统计）、`/analytics/costs`（成本分析）、`/analytics/evaluation`（效果评估） |
| 权限码 | `analytics:view` |
| 数据来源 | `conversations`、`conversation_turns`、`conversation_annotations`（见 conversation-plan §4） |
| PRD 条款 | §5.2、§5.3（只读权限码） |

---

## 2. 架构设计

### 2.1 后端架构

```
src/modules/analytics/
├── api.py        # /api/v1/analytics/*；挂 get_current_user + require_permission("analytics:view")
├── service.py    # 用量/成本/评估聚合计算 + 导出
├── repository.py # 只读聚合 SQL（按时间窗、按 Agent/模型/用户分组）
├── schema.py     # Pydantic v2：UsageStats / CostStats / EvaluationStats 及子结构
└── model.py      # 无独立 ORM 模型（读取 conversations 等表）
```

- 统一查询参数：`start`、`end`（自然日，可选；默认近 7 天）、`agent_id`（可选，过滤单个 Agent）。
- 聚合口径与 dashboard-plan §4.3 保持一致：`calls` = 会话数；`tokens` = `total_tokens` 之和；`cost` = `total_cost` 之和；`avgResponseTime` = `total_duration / turn_count` 均值（秒）；`successRate` = 非 `error` 会话占比。
- 不建独立统计表：直接对 `conversations`（及 `conversation_annotations`）做聚合；如后续数据量增大，可引入 `usage_daily_stats` 预聚合表（本期不建，见 §4）。

### 2.2 接口清单

| 方法 | 路径 | 说明 | V2 鉴权 | 响应 data |
|---|---|---|---|---|
| GET | `/api/v1/analytics/usage` | 用量统计（`overview/daily/byAgent/byModel/byUser`） | `analytics:view` | `UsageStats` |
| GET | `/api/v1/analytics/cost` | 成本分析（`overview/daily/byModel/byAgent/byTool/trend`） | `analytics:view` | `CostStats` |
| GET | `/api/v1/analytics/evaluation` | 效果评估（`overview/distribution/daily/byAgent/issues/improvements`） | `analytics:view` | `EvaluationStats` |
| GET | `/api/v1/analytics/{type}/export` | 报表导出（`type∈{usage,cost,evaluation}`，`?format=csv|json|xlsx`） | `analytics:view` | 文件流（`Content-Disposition: attachment`） |

**响应结构（沿用前端 Mock 数据形状）**

| 接口 | 字段 |
|---|---|
| `usage` | `overview{ totalCalls, totalTokens, totalCost, avgResponseTime, successRate, period }`；`daily[]{ date, calls, tokens, cost, avgResponseTime, successRate }`；`byAgent[]{ agentId, agentName, calls, tokens, cost, successRate }`；`byModel[]{ modelId, modelName, calls, tokens, cost, avgResponseTime }`；`byUser[]{ userId, userName, calls, tokens, cost, avgSatisfaction }` |
| `cost` | `overview{ totalCost, modelCost, toolCost, storageCost, otherCost, period }`；`daily[]{ date, total, model, tool, storage, other }`；`byModel[]{ modelId, modelName, cost, percentage, calls }`；`byAgent[]{ agentId, agentName, cost, percentage }`；`byTool[]{ toolId, toolName, cost, calls }`；`trend{ current, previous, change, forecast }` |
| `evaluation` | `overview{ avgSatisfaction, totalEvaluations, positiveRate, negativeRate, neutralRate, period }`；`distribution{ score5, score4, score3, score2, score1 }`；`daily[]{ date, avgScore, evaluations, positiveRate }`；`byAgent[]{ agentId, agentName, avgScore, evaluations, positiveRate }`；`issues[]{ issue, count, percentage }`；`improvements[]{ suggestion, priority, mentions }` |

- `byTool` / `toolCost`：工具调用成本；V1 数据模型无工具调用计费明细表，V2 返回 0/空数组（前端展示空态），不伪造数据；后续引入工具计费字段后补齐。
- `distribution`（评分分布）：按 `conversation_annotations.rating` 1–5 分组计数。
- `issues` / `improvements`：按标注 `tags` 分组统计出现次数；`improvements` 可基于同组标签生成建议，无标注时返回空数组。
- `trend.forecast`：按本月至今日均 × 当月天数线性外推。

### 2.3 错误码

| 业务码 | message | 触发 |
|---|---|---|
| `47001`（规划） | 不支持的报表类型 | `type ∉ {usage, cost, evaluation}` |
| `47002`（规划） | 不支持的导出格式 | `format` 非法 |
| `40301` | 无权限 | 缺 `analytics:view` |

### 2.4 前端架构

| 文件 | 说明 |
|---|---|
| `app/src/pages/analytics/Analytics.tsx` | 用量统计页：概览卡、日趋势、Agent/模型/用户分布 |
| `app/src/pages/analytics/CostAnalysis.tsx` | 成本分析页：成本概览、趋势、按模型/Agent/工具占比、预算/预测 |
| `app/src/pages/analytics/Evaluation.tsx` | 效果评估页：满意度概览、评分分布、日趋势、Agent 评估、问题排行、改进建议 |
| `app/src/services/api/analytics.ts` | `getUsageStats / getCostStats / getEvaluationStats / exportReport(type, format)`（已存在） |
| `app/src/services/analytics.ts` | Mock/API 切换 |
| `app/src/services/types/analytics.ts` | 类型（V2 统一为 `UsageStats / CostStats / EvaluationStats`，清理旧定义） |
| `app/src/App.tsx` | 路由 `/analytics`、`/analytics/costs`、`/analytics/evaluation` |

- 权限显隐：「数据统计」菜单需 `analytics:view`；无权限直接访问三个路由 → 403 页；内页导出按钮随 `analytics:view`（有即显示）。
- 日期筛选：近 7 天 / 近 30 天 / 自定义范围，驱动 `start/end` 查询参数。

---

## 3. UI 设计（页面设计）

### 3.1 静态原型与设计规范

- 静态原型：`docs/ui/v8_analytics.html`（用量统计 / 成本分析 / 效果评估 三区块）。
- 设计规范：`docs/design/ui/ChenguangAgentDesign.md`；页面说明：`app/docs/08-数据统计.md`。

### 3.2 页面清单

| 路由 | 页面 | 要点 |
|---|---|---|
| `/analytics` | 用量统计 | 4 张概览卡（总调用/总 Token/总成本/平均响应-成功率）、日趋势折线、按 Agent 排行表、按模型分布、按用户分布 |
| `/analytics/costs` | 成本分析 | 成本概览（模型/工具/存储/其他）、日成本堆叠图、按模型/Agent/工具占比、趋势（环比/预测）、导出 |
| `/analytics/evaluation` | 效果评估 | 满意度概览（平均分/正负中占比）、评分分布柱状、日趋势、Agent 评估表、常见问题排行、改进建议 |

### 3.3 用量统计线框（`/analytics`）

```
┌──────────────────────────────────────────────────────────────┐
│ 数据统计 · 用量统计         [近7天 ▼] [自定义时间]  [导出 ▼]  │
├──────────────────────────────────────────────────────────────┤
│ ┌────────┐┌────────┐┌────────┐┌────────────┐                 │
│ │总调用   ││总Token ││总成本   ││平均响应/成功率│               │
│ │125,678 ││45.7M   ││¥1,234  ││1.2s / 98.5% │                 │
│ └────────┘└────────┘└────────┘└────────────┘                 │
│ ┌──────────────────────────────────────────────────────────┐ │
│ │ 日趋势：调用 / Token / 成本（折线图）                      │ │
│ └──────────────────────────────────────────────────────────┘ │
│ ┌───────────────────────┐┌─────────────────────────────────┐ │
│ │ 按 Agent 排行          ││ 按模型 / 按用户分布              │ │
│ └───────────────────────┘└─────────────────────────────────┘ │
└──────────────────────────────────────────────────────────────┘
```

### 3.4 成本分析与效果评估

- 成本分析：成本构成（模型/工具/存储/其他）占比图 + 日趋势 + 环比 `change` + 预测 `forecast`；工具成本无数据时显示「暂无数据」。
- 效果评估：评分分布 5→1 柱状图；`issues` 排行（问题、次数、占比）；`improvements` 建议列表（优先级 high/medium/low 徽标）。
- 权限：三页均需 `analytics:view`（菜单 + 路由守卫）；无权限 → 403 页。
- 加载/空态：各区块独立加载；无会话时概览显示 0、图表展示空态文案。

---

## 4. 数据库设计

### 4.1 概念模型（类图）

统计模块**不拥有独立业务表**，为聚合只读视图（由 conversation 模块四张表派生）：

```mermaid
classDiagram
    class AnalyticsView {
        +UsageStats usage
        +CostStats cost
        +EvaluationStats evaluation
    }
    class UsageStats {
        +object overview
        +array daily
        +array byAgent
        +array byModel
        +array byUser
    }
    class CostStats {
        +object overview
        +array daily
        +array byModel
        +array byAgent
        +array byTool
        +object trend
    }
    class EvaluationStats {
        +object overview
        +object distribution
        +array daily
        +array byAgent
        +array issues
        +array improvements
    }
    class Conversation {
        +bigint id
        +bigint agent_id
        +bigint user_id
        +string status
        +int turn_count
        +int total_tokens
        +decimal total_cost
        +int total_duration
        +string satisfaction
        +datetime started_at
    }
    class ConversationTurn {
        +bigint id
        +bigint conversation_id
        +string model
        +int input_tokens
        +int output_tokens
    }
    class ConversationAnnotation {
        +bigint id
        +bigint conversation_id
        +int rating
        +json tags
    }

    AnalyticsView *-- UsageStats
    AnalyticsView *-- CostStats
    AnalyticsView *-- EvaluationStats
    AnalyticsView ..> Conversation : 聚合读取
    AnalyticsView ..> ConversationTurn : 聚合读取（模型维度）
    AnalyticsView ..> ConversationAnnotation : 聚合读取（评估维度）
```

### 4.2 物理模型（ER 模型）

统计模块**不建表**；以下为聚合读取依赖的既有表（来自 conversation-plan §4，实线为数据库外键，均为只读）：

```mermaid
erDiagram
    conversations ||--o{ conversation_turns : "conversation_id"
    conversations ||--o| conversation_annotations : "conversation_id"

    conversations {
        bigint id PK
        bigint agent_id FK
        bigint user_id FK
        varchar status "active/completed/error"
        int turn_count
        int total_tokens
        decimal total_cost
        int total_duration
        varchar satisfaction
        datetime started_at "聚合时间维度"
    }
    conversation_turns {
        bigint id PK
        bigint conversation_id FK
        varchar model "模型维度"
        int input_tokens
        int output_tokens
        int total_duration
    }
    conversation_annotations {
        bigint id PK
        bigint conversation_id FK,UK
        int rating "1-5"
        json tags "问题/改进标签"
    }
```

> 预留（本期不建）：`usage_daily_stats`（`date PK, agent_id, calls, input_tokens, output_tokens, cost, avg_latency, success_rate`）作为预聚合缓存在数据量增大时引入；V2 直接实时聚合。

### 4.3 聚合口径（表结构说明）

| 指标 | 口径（基于 conversations / turns / annotations） |
|---|---|
| `totalCalls` / `daily[].calls` | 时间窗内会话数（`COUNT(conversations.id)`）；`daily` 按 `DATE(started_at)` 分组 |
| `totalTokens` / `daily[].tokens` | `SUM(conversations.total_tokens)` |
| `totalCost` / `daily[].cost` | `SUM(conversations.total_cost)`；`modelCost` = 会话成本合计，`toolCost`/`storageCost`/`otherCost` V2 为 0 |
| `avgResponseTime` | `AVG(conversations.total_duration / NULLIF(turn_count,0)) / 1000`（秒） |
| `successRate` | `COUNT(status != 'error') / COUNT(*) * 100` |
| `byAgent` | `GROUP BY agent_id`（Agent 名称用 `agent_name` 快照） |
| `byModel` | `conversation_turns` 按 `model` 分组 `COUNT / SUM(input_tokens+output_tokens)`；成本按会话成本占比分摊（V2 简化） |
| `byUser` | `GROUP BY user_id` + 平均评分来自 `conversation_annotations.rating` |
| `evaluation.overview` | 平均分 `AVG(rating)`；正向率 = `conversations.satisfaction='positive'`（或 `rating>=4`）占比；负向/中性同理 |
| `distribution` | `conversation_annotations.rating` 1–5 分组计数 |
| `issues` / `improvements` | 标注 `tags` 展开分组计数与占比；`mentions` = 次数 |

### 4.4 V2 迁移

- 统计模块**无表结构变更、无迁移脚本**。
- 权限拦截：`/analytics/*` 全部接口挂 `get_current_user` + `require_permission("analytics:view")`。
- 前置依赖：`conversations / conversation_turns / conversation_annotations` 表由 conversation-plan 迁移创建；表未落地前统计接口返回零值结构。
- 前端类型整理：统一 `services/types/analytics.ts` 为 `UsageStats / CostStats / EvaluationStats`。

---

## 5. 实施任务（无代码）

- [ ] **Task 1 — 后端聚合模块**：新建 `src/modules/analytics`（api/service/repository/schema），实现 usage/cost/evaluation 三个聚合接口与导出接口；全部挂 `require_permission("analytics:view")`。
- [ ] **Task 2 — 聚合口径**：按 §4.3 实现 SQL（时间窗 + 分组 + 空数据零值结构）；确保 `conversations.started_at` 等索引可用。
- [ ] **Task 3 — 导出**：`GET /analytics/{type}/export?format=...` 生成文件流，非法 type/format 返回业务错误。
- [ ] **Task 4 — 前端对接与类型整理**：统一 `types/analytics.ts`；三页对接真实接口；菜单/路由守卫按 `analytics:view`；空态/加载态/日期筛选。
- [ ] **Task 5 — 回归验收**：按 §6。

---

## 6. 验收标准

- [ ] 匿名访问 `/analytics/usage` → 401；无 `analytics:view` 的用户访问四类接口 → 40301；前端无菜单且直达路由显示 403 页。
- [ ] `viewer` / `operator` / `admin` / 超管持 `analytics:view` 可查看全部统计（全局视角，不裁剪）。
- [ ] usage / cost / evaluation 响应字段与前端 `UsageStats / CostStats / EvaluationStats` 一致；空数据返回零值/空数组。
- [ ] `export` 支持 `usage/cost/evaluation`，非法 type/format 返回业务错误。
- [ ] 统计口径与工作台一致：同一时间窗下 `usage.daily[].calls` 与工作台趋势点同日相等。
- [ ] 无标注时 `evaluation` 平均分为 0 / 空，不报错。
