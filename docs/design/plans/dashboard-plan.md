# 工作台模块计划书（dashboard-plan.md）

> **基线**：`docs/prd/PROJECT_SPEC_V2.md`（V2 基线：工作台仅需登录；全局权限码见 rbac-plan）；`docs/PROJECT_SPEC.md`（V1 功能基线）；`app/docs/01-工作台.md`。
> **文档定位**：只写设计文档（架构设计 / UI 设计 / 数据库设计），**不编写代码**。
> **关联**：授权与菜单显隐见 [rbac-plan.md](rbac-plan.md)；数据来源见 [conversation-plan.md](conversation-plan.md)、[analytics-plan.md](analytics-plan.md)、[agent-plan.md](agent-plan.md)。

**Goal:** 工作台（`/`）——登录后的首页看板：核心指标卡（今日调用/Token 消耗/成本/活跃 Agent）、调用趋势、Agent 排名、近期告警与资源使用，全部由后端聚合只读接口提供，**不设独立权限码，登录即可访问**。

**Architecture:** 前后端分离。后端新增聚合只读模块 `src/modules/dashboard`（不落业务表，从会话/Agent/模型等表或统计表读取聚合）；前端 `app/src/pages/Dashboard.tsx` 通过 `app/src/services/api/dashboard.ts` 调 5 个只读接口。

**Tech Stack:** React 19 / TypeScript / Vite 7 / Shadcn UI (Radix) / Tailwind CSS v4 / lucide-react（图表沿用现有轻量实现）；FastAPI / SQLAlchemy 2.0 async / Pydantic v2。

**Spec:** `docs/prd/PROJECT_SPEC_V2.md`（§5 授权：工作台登录即可）

## 全局约束（Global Constraints）

- 前后端分离，非单体；前端仅 PC Web（无移动端/小程序）；统一 `/api/v1` 前缀、`ResponseSchema`、`BizException`。
- 工作台是登录后默认落地页：**不挂 `require_permission`**，只挂 `get_current_user`；无角色用户也可访问。
- 数据只读：工作台无任何写接口、不产生业务数据。
- 无独立权限码；侧边栏「工作台」菜单恒显示（仅登录守卫）。
- 本计划书只产出文档，不写代码。

## 审查重点（Review Focus）

- 任意已登录用户（含 `viewer`、无角色用户）访问 `/` 与 5 个 `/dashboard/*` 接口均成功（200），不返回 40301/40302。
- 未登录访问 `/dashboard/stats` 必须 401；前端未登录访问 `/` 重定向 `/login`。
- 空数据状态（无会话、无 Agent、无告警）：接口返回零值/空数组而非报错，页面展示空态而非白屏。
- 聚合口径一致：`todayCalls`、趋势、Agent 排名、`analytics/usage` 对同一数据源口径一致（按天、按 UTC+8 自然日）。
- 数据量增长：聚合查询必须走索引 + 默认时间窗（近 7 天），不得全表扫描拖垮首页。
- V2 变更后（新增 `created_by`、归属）不影响工作台数据可见性：工作台为全局视角（不按 owner 过滤）。

---

## 1. 模块概述

| 项 | 内容 |
|---|---|
| 负责 | 工作台首页：指标卡、趋势图、Agent 排名、近期告警、资源使用 |
| 后端模块 | `src/modules/dashboard`（聚合只读，**待建**；V1 前端已有 Mock/API 双实现、后端尚无此模块） |
| 前端路由 | `/`（`Dashboard.tsx`，位于 `DashboardLayout` 内） |
| 权限 | 登录即可（无权限码） |
| 数据来源 | 会话/轮次（conversation）、Agent（agents）、模型（models）、告警（规划，见 §4） |

---

## 2. 架构设计

### 2.1 后端架构

```
src/modules/dashboard/
├── api.py          # 5 个 GET 接口，全部 Depends(get_current_user)
├── service.py      # 聚合计算：今日/近7天/排名/资源使用
├── repository.py   # 只读聚合 SQL（COUNT/SUM/GROUP BY）
├── schema.py       # DashboardStats / TrendPoint / AgentRanking / AlertItem / ResourceUsage
└── model.py        # 无独立 ORM 模型（不落业务表）
```

- 路由前缀：`/dashboard`；全部 `Depends(get_current_user)`，**无** `require_permission`。
- 聚合口径以 `Asia/Shanghai` 自然日为「今日」；趋势默认近 7 天（可扩展 `days` 参数，默认 7）。
- 不建独立统计表：直接对 `conversations` / `conversation_turns` 做索引聚合；若后续数据量增大再引入 `usage_daily_stats`（见 analytics-plan §4，本期工作台不依赖）。

### 2.2 接口清单

| 方法 | 路径 | 说明 | 鉴权 | 响应 data |
|---|---|---|---|---|
| GET | `/api/v1/dashboard/stats` | 今日指标卡 | 登录 | `DashboardStats{ today_calls, today_calls_trend, token_usage, token_usage_trend, cost, cost_trend, active_agents, total_agents, active_agents_trend }` |
| GET | `/api/v1/dashboard/trends` | 近 7 天调用/Token 趋势 | 登录 | `TrendPoint[]{ date, calls, tokens }` |
| GET | `/api/v1/dashboard/top-agents` | 今日调用 Top5 Agent | 登录 | `AgentRanking[]{ agent_id, agent_name, calls, success_rate, avg_latency }` |
| GET | `/api/v1/dashboard/recent-alerts` | 近期告警（最多 5 条） | 登录 | `AlertItem[]{ id, level, message, time, status }` |
| GET | `/api/v1/dashboard/resource-usage` | 资源使用率（模型配额/存储等） | 登录 | `ResourceUsage[]{ name, used, total, percentage, unit }` |

- 趋势字段映射：前端 `TrendData{date, calls, tokens}` ← 响应 `TrendPoint{date, calls, tokens}`。
- Trend 值（`*_trend`）为相对昨日/上周的百分比变化（一位小数，如 `12.5`，下降为负数）。
- `active_agents` = `status = 'active'` 的 Agent 数（Agent 状态枚举 `active/inactive/error/draft`，见 agent-plan §4.3）；`total_agents` = 全部 Agent 数。
- `recent-alerts`：V2 阶段告警暂无真实数据源，接口返回空数组 `[]`（前端展示空态），不伪造告警；后续告警模块上线后接入。

### 2.3 错误码

| 业务码 | message | 触发 |
|---|---|---|
| 401 | 未登录/登录失效（沿用认证错误） | `get_current_user` |

工作台无专属业务错误码；参数异常沿用框架校验错误。

### 2.4 前端架构

| 文件 | 说明 |
|---|---|
| `app/src/pages/Dashboard.tsx` | 工作台页面：4 张指标卡 + 趋势图 + Agent 排名 + 近期告警 + 资源使用 |
| `app/src/services/api/dashboard.ts` | 5 个接口封装（已存在） |
| `app/src/services/mock/dashboard.ts` | Mock 数据（已存在） |
| `app/src/services/dashboard.ts` | 按 `VITE_USE_MOCK` 切换 |
| `app/src/types/dashboard.ts`（`services/types/dashboard.ts`） | `DashboardStats / TrendData / AgentRanking / Alert / ResourceUsage`（已存在） |
| `app/src/App.tsx` | `/` → `Dashboard`（`DashboardLayout` 内，`AuthGuard` 保护） |
| `app/src/layouts/DashboardLayout.tsx` | 侧边栏「工作台」菜单恒显示；V2 右下角助手气泡见 assistant-plan |

- 不消费 `AuthContext.hasPermission`（工作台无需权限码判断）。
- 加载态：各卡片独立 Skeleton；接口失败展示错误占位与重试按钮，不阻塞其它区块。

---

## 3. UI 设计（页面设计）

### 3.1 静态原型与设计规范

- 静态原型：`docs/ui/v1_dashboard.html`（纯 HTML + CSS + JS，可直接浏览器打开）。
- 设计规范：`docs/design/ui/ChenguangAgentDesign.md`；页面说明：`app/docs/01-工作台.md`。
- 版式：240px 深色侧边栏 + 顶栏（面包屑「工作台」+ 用户头像/退出）+ 内容区最大宽容器、4 列指标卡、2 列图表行。

### 3.2 页面线框（`/`）

```
┌──────────────────────────────────────────────────────────────────────┐
│ 辰光 Agent 平台   │ 工作台                                         👤 │
├───────────────────┼──────────────────────────────────────────────────┤
│ ▸ 工作台           │ ┌────────┐┌────────┐┌────────┐┌────────┐        │
│   Agent管理        │ │今日调用 ││Token消耗││今日成本 ││活跃Agent│        │
│   模型管理         │ │ 1,284  ││ 2.4M   ││ ¥38.50 ││ 3/8    │        │
│   Prompt管理       │ │ +12.5% ││ +8.2%  ││ -3.1%  ││ +1     │        │
│   知识库管理       │ └────────┘└────────┘└────────┘└────────┘        │
│   工具管理         │ ┌──────────────────────────┐┌──────────────────┐│
│   对话日志         │ │ 调用趋势（近7天） 折线图   ││ 近期告警          ││
│   数据统计         │ │                          ││ ⚠ 模型响应超时    ││
│   系统管理         │ │                          ││ ℹ 新增模型已上线  ││
│                    │ └──────────────────────────┘└──────────────────┘│
│                    │ ┌──────────────────────────┐┌──────────────────┐│
│                    │ │ Agent 调用排行（Top5）    ││ 资源使用率        ││
│                    │ │ 1 客服助手  320  98.2%   ││ 模型配额 ▓▓▓░ 72% ││
│                    │ │ 2 数据分析  210  96.0%   ││ 存储空间 ▓▓░░ 48% ││
│                    │ └──────────────────────────┘└──────────────────┘│
└───────────────────┴──────────────────────────────────────────────────┘
```

### 3.3 区块与交互

| 区块 | 数据接口 | 交互 / 状态 |
|---|---|---|
| 指标卡 ×4 | `GET /dashboard/stats` | 趋势箭头（↑ 绿 / ↓ 红）；加载 Skeleton；点击「活跃 Agent」跳 `/agents` |
| 调用趋势 | `GET /dashboard/trends` | 近 7 天折线/柱状；空数据展示「暂无调用数据」 |
| Agent 排行 Top5 | `GET /dashboard/top-agents` | 行点击跳 `/agents/:id`；无数据空态 |
| 近期告警 | `GET /dashboard/recent-alerts` | 空数组展示「暂无告警」；告警级别色：info 蓝 / warning 黄 / error 橙 / critical 红 |
| 资源使用率 | `GET /dashboard/resource-usage` | 进度条；>80% 橙色、>90% 红色 |

- 自适应：≥1280px 两列布局；1024–1279px 单列堆叠（原型含断点）。
- 权限可见性：登录即可见；无权限码控制。

---

## 4. 数据库设计

### 4.1 概念模型（类图）

工作台**无自有实体**，仅作为读取视图依赖以下实体（虚线表示只读依赖）：

```mermaid
classDiagram
    class DashboardView {
        +DashboardStats stats
        +TrendPoint[] trends
        +AgentRanking[] topAgents
        +AlertItem[] recentAlerts
        +ResourceUsage[] resourceUsage
    }
    class DashboardStats {
        +int todayCalls
        +float tokenUsage
        +float cost
        +int activeAgents
        +int totalAgents
    }
    class TrendPoint {
        +date date
        +int calls
        +int tokens
    }
    class AgentRanking {
        +bigint agentId
        +string agentName
        +int calls
        +float successRate
        +int avgLatency
    }
    class Conversation {
        +bigint id
        +bigint agent_id
        +int total_tokens
        +float total_cost
        +datetime started_at
    }
    class ConversationTurn {
        +bigint id
        +bigint conversation_id
        +int input_tokens
        +int output_tokens
        +int duration
        +datetime created_at
    }
    class Agent {
        +bigint id
        +varchar name
        +varchar status
    }
    class Alert {
        +bigint id
        +string level
        +string message
        +datetime created_at
    }

    DashboardView ..> Conversation : 只读聚合
    DashboardView ..> ConversationTurn : 只读聚合
    DashboardView ..> Agent : 只读聚合
    DashboardView ..> Alert : 只读（告警模块上线后）
    DashboardView *-- DashboardStats
    DashboardView *-- TrendPoint
    DashboardView *-- AgentRanking
```

### 4.2 物理模型（ER 模型）

工作台自身**不建表**；以下为聚合读取涉及的既有/规划表及字段依赖（虚线为读取依赖，非数据库外键）：

```mermaid
erDiagram
    agents ||..o{ conversations : "读取: agent_id"
    conversations ||..o{ conversation_turns : "读取: conversation_id"

    agents {
        bigint id PK
        varchar name
        varchar status "active/inactive/error/draft"
        datetime created_at
    }
    conversations {
        bigint id PK
        bigint agent_id FK
        int total_tokens
        decimal total_cost
        varchar status
        datetime started_at
    }
    conversation_turns {
        bigint id PK
        bigint conversation_id FK
        int input_tokens
        int output_tokens
        int duration
        boolean success
        datetime created_at
    }
```

> `conversations` / `conversation_turns` 的完整物理模型见 conversation-plan.md §4（本模块仅读取其中聚合字段）。`alerts` 表为后续告警模块规划，本期无真实数据源。

### 4.3 聚合口径（表结构说明）

工作台无表结构；以下为接口聚合口径（与 analytics-plan 保持一致）：

| 指标 | 口径 |
|---|---|
| `today_calls` | `conversations` 中 `started_at` 落在今日（Asia/Shanghai）的会话数（或 `conversation_turns` 轮次数，按最终实现统一设定，见审查重点） |
| `token_usage` | 今日会话 `total_tokens` 之和（= input + output tokens） |
| `cost` | 今日会话 `total_cost` 之和（元） |
| `active_agents` | `agents.status = 'active'` 计数 |
| `total_agents` | `agents` 总计数 |
| `trends` | 近 7 天按自然日 `GROUP BY DATE(started_at)` 统计 calls / tokens |
| `top-agents` | 今日按 `agent_id` 分组 `COUNT(*)` 降序 Top5，附 `success_rate`、`avg_latency` |
| `resource-usage` | 规划口径：模型配额/存储空间使用率；V2 阶段返回空数组或按 provider/model 的静态配置计算 |
| `recent-alerts` | V2 阶段返回 `[]`；告警模块上线后读 `alerts` 最近 5 条 |

### 4.4 V2 迁移

- 工作台**无表结构变更、无迁移脚本**。
- V2 影响：`/dashboard/*` 5 个接口必须挂 `get_current_user`（防匿名访问）；工作台数据为全局视角，**不按 `created_by` 过滤**。
- 若 `conversations` 尚未建表（见 conversation-plan），工作台聚合接口返回零值/空数组（或 Mock），待会话表落地后自动生效。

---

## 5. 实施任务（无代码）

- [ ] **Task 1 — 后端聚合模块**：新建 `src/modules/dashboard`（api/service/repository/schema），实现 5 个只读接口，全部挂 `get_current_user`。
- [ ] **Task 2 — 聚合口径与索引**：按 §4.3 实现 SQL；确保 `conversations.started_at`、`conversation_turns.conversation_id` 有索引；空数据返回零值/空数组。
- [ ] **Task 3 — 前端对接**：确认 `services/api/dashboard.ts` 与响应字段一致；补加载 Skeleton、空态、错误重试。
- [ ] **Task 4 — 回归**：匿名 401；任意已登录角色（viewer/operator/admin）均可访问 `/` 与 5 个接口。

---

## 6. 验收标准

- [ ] 登录后默认进入 `/`，指标卡、趋势、排行、告警、资源使用 5 个区块正常加载。
- [ ] `viewer` / `operator` / `admin` / 超管 / 无角色已登录用户访问工作台均成功（不出现 403）。
- [ ] 未登录访问 `/dashboard/stats` → 401；未登录访问 `/` 重定向 `/login`。
- [ ] 无会话/无 Agent 时显示空态而非报错。
- [ ] 聚合口径与 `analytics/usage` 一致（同一自然日同一数据源）。
- [ ] 工作台无写操作入口，不因 `created_by` 归属过滤数据。
