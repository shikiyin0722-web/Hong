# Agent 管理模块计划书（agent-plan.md）

> **基线**：`docs/prd/PROJECT_SPEC_V2.md` §5（授权：`agent:*` 权限码 + 归属校验）、§5.6（审计：delete）、§7（`agents.created_by` 改造）；`docs/PROJECT_SPEC.md`；`app/docs/02-Agent管理.md`。
> **文档定位**：只写设计文档（架构设计 / UI 设计 / 数据库设计），**不编写代码**。
> **关联**：授权机制见 [rbac-plan.md](rbac-plan.md)；权限码/归属拦截的写法以该文为准。

**Goal:** Agent 管理：Agent 的 CRUD、启停、发布/版本/回滚、测试与监控页面；V2 接入 `agent:*` 权限码、对象归属校验（写操作 owner/超管），`agents.created_by` 由用户名改造为 `users.id`。

**Architecture:** 前后端分离。后端 `src/modules/agent`（五件套：api/service/repository/model/schema），API 层挂 `require_permission("agent:*")`，Service 层写操作做归属校验；前端 `app/src/pages/agents/*` + `app/src/services/{api,mock}/agent.ts`。

**Tech Stack:** React 19 / TypeScript / Vite 7 / React Router v7 / Shadcn UI (Radix) / Tailwind CSS v4 / lucide-react；FastAPI / SQLAlchemy 2.0 async / Pydantic v2 / Alembic。

**Spec:** `docs/prd/PROJECT_SPEC_V2.md`

## 全局约束（Global Constraints）

- 前后端分离，非单体；前端仅 PC Web；统一 `/api/v1` 前缀、`ResponseSchema`、`PageResult`、`BizException`（HTTP 200 + 业务码）。
- 权限码：`agent:list` `agent:create` `agent:edit` `agent:delete` `agent:test` `agent:publish`；精确匹配；持任一 `agent:*` 即隐式拥有 `agent:list`。
- 两层授权（方案 A）：读接口仅权限码；写接口（create 之外对资源实例的 edit/delete/start/stop/publish/rollback/test）需 `owner`（`created_by == user.id`）或超管，否则 `40302`；`created_by IS NULL` 为公共资源。
- 审计：`DELETE /agents/{id}` 成功写 `audit_logs`（`action=delete, module=agent, target_id=agent.id`）。
- 本计划书只产出文档，不写代码。

## 审查重点（Review Focus）

- 归属边界：`operator` 对他人创建的 Agent 执行 `PUT /agents/{id}`、`DELETE`、`start/stop`、`publish/rollback` 必须 `40302`；对自己的成功；超管任意成功；公共资源（`created_by IS NULL`）持权限码即可操作。
- 读放开：`viewer` 可查看全部 Agent 列表、详情、版本列表（含他人创建的），不做数据范围裁剪。
- 启动状态机：`start` 对已激活（`status=active`）的 Agent 返回 `45002`；`stop` 对已停止（`status=inactive`）的 Agent 返回 `45003`；`status` 枚举为 `active / inactive / error / draft`，新建默认 `draft`（`create` 时写入）；不改变状态的调用不写审计。
- 权限码与动作错配：有 `agent:edit` 无 `agent:publish` 的用户 `POST /agents/{id}/publish` 必须 `40301`（`start/stop` 归 `agent:edit`）。
- 删除 Agent 后：`agent_versions` 级联删除；`agents.model_id` 指向不存在模型时回退 NULL（`models` 删除为 `SET NULL`）。
- 存量种子资源 `created_by` 为用户名，迁移后按 username 回填为 `admin` 的 user_id，找不到则 NULL。

---

## 1. 模块概述

| 项 | 内容 |
|---|---|
| 负责 | Agent 列表/详情/创建/编辑/删除、启动/停止、发布版本、版本列表、版本回滚、测试页、运行监控页 |
| 后端模块 | `src/modules/agent`（`api.py/service.py/repository.py/model.py/schema.py`） |
| 前端路由 | `/agents`、`/agents/create`、`/agents/:id`、`/agents/:id/edit`、`/agents/:id/test`、`/agents/:id/versions`、`/agents/:id/monitor` |
| 权限码 | `agent:list` `agent:create` `agent:edit` `agent:delete` `agent:test` `agent:publish` |
| PRD 条款 | §5.2 权限码、§5.3 两层授权、§5.6 审计、§7 数据模型变更 |

---

## 2. 架构设计

### 2.1 后端架构

```
src/modules/agent/
├── api.py        # /api/v1/agents 路由；挂 get_current_user + require_permission
├── service.py    # 业务逻辑 + 归属校验（写操作）+ 审计写入
├── repository.py # Agent / AgentVersion 数据访问
├── model.py      # ORM：Agent(agents) / AgentVersion(agent_versions)
└── schema.py     # Pydantic v2：AgentCreate/Update/Read、AgentVersionRead、Publish/Rollback 入参
```

- 模型 `agents.model_id` → `models.id`（`ON DELETE SET NULL`）；`agents.created_by` V2 改造为 `BIGINT NULL` FK → `users.id`（`ON DELETE SET NULL`）。
- Service 写操作统一调用归属判定（`created_by == user.id or user.is_superuser or created_by is None`）；失败抛 `40302`。

### 2.2 接口清单

| 方法 | 路径 | 说明 | V2 鉴权 | 归属校验 |
|---|---|---|---|---|
| POST | `/api/v1/agents` | 创建 Agent（`created_by = current_user.id`） | `agent:create` | –（新建自动属己） |
| GET | `/api/v1/agents` | 分页列表（`page/page_size/keyword`；V2 扩展筛选参数 status/type） | `agent:list`（隐式兜底） | 无（读放开） |
| GET | `/api/v1/agents/{agent_id}` | 详情 | `agent:list` | 无 |
| PUT | `/api/v1/agents/{agent_id}` | 更新 Agent | `agent:edit` | ✔ → 40302 |
| DELETE | `/api/v1/agents/{agent_id}` | 删除 Agent（级联版本） | `agent:delete` | ✔ → 40302 |
| POST | `/api/v1/agents/{agent_id}/start` | 启动 | `agent:edit` | ✔ → 40302 |
| POST | `/api/v1/agents/{agent_id}/stop` | 停止 | `agent:edit` | ✔ → 40302 |
| POST | `/api/v1/agents/{agent_id}/publish` | 发布版本（`{changelog}`） | `agent:publish` | ✔ → 40302 |
| GET | `/api/v1/agents/{agent_id}/versions` | 版本列表 | `agent:list` | 无 |
| POST | `/api/v1/agents/{agent_id}/rollback` | 回滚版本（`{version_id}`） | `agent:publish` | ✔ → 40302 |

> 回滚入参契约：后端 `RollbackRequest` 为 `version_id: int`（版本记录 ID）；现状前端 `services/api/agent.ts` 发送 `{version}`（版本号），**V2 统一为 `version_id`**，前端 service 与版本页调用同步改造（列入前端改造点，见 §2.4）。
> 测试页 `/agents/:id/test` 前端调用既有 Mock/占位实现（后端暂无 `POST /agents/{id}/test` 接口，V2 不新增）；前端入口/按钮按 `agent:test` 显隐。

### 2.3 错误码

| 业务码 | message | 触发 |
|---|---|---|
| `45001` | Agent 不存在 | 详情/更新/删除/启停/发布/回滚查不到 Agent（`get_versions` 现不校验主体存在） |
| `45002` | Agent 已在运行中 | `start` 时 `status == active` |
| `45003` | Agent 已停止 | `stop` 时 `status == inactive` |
| `45004` | 版本不存在 | `rollback` 指定的 `version_id` 不存在/不属于该 Agent |
| `40301` | 无权限 | 缺权限码（rbac-plan） |
| `40302` | 无权限操作该资源 | 写操作非 owner 且非超管（rbac-plan） |

### 2.4 前端架构

| 文件 | 说明 |
|---|---|
| `app/src/pages/agents/AgentList.tsx`（及 `Create/Detail/Edit/Test/Versions/Monitor`） | 对应路由页面 |
| `app/src/services/api/agent.ts` | `getAgents/getAgent/createAgent/updateAgent/deleteAgent/startAgent/stopAgent/publishAgent/getAgentVersions/rollbackAgent` |
| `app/src/services/agent.ts` | Mock/API 切换 |
| `app/src/services/types/agent.ts` | `Agent / AgentVersion` 等类型 |
| `app/src/App.tsx` | 路由见 §1 |
| `app/src/components/AuthGuard.tsx`（rbac-plan 增强） | 路由权限码校验 + 403 页 |

- 权限落地（`AuthContext`）：侧边栏「Agent管理」需 `agent:list`；「创建 Agent」按钮需 `agent:create`；行内「编辑/启停」需 `agent:edit` 且 owner/超管；「删除」需 `agent:delete` 且 owner/超管；「发布/回滚」需 `agent:publish` 且 owner/超管；「测试」入口需 `agent:test`。
- 发布弹窗：输入 `changelog` 后调 `POST /{id}/publish`；版本页展示版本号、changelog、发布人、发布时间、当前版本标记。
- **前端改造点**：`services/api/agent.ts` 的 `rollbackAgent(id, version)` 入参改为 `version_id`（发送 `{ version_id: <版本记录 ID> }`）；版本页回滚传当前选中版本行的 `id`。

---

## 3. UI 设计（页面设计）

### 3.1 静态原型与设计规范

- 静态原型：`docs/ui/v2_agents.html`（Agent 列表 / 卡片与表格视图 / 创建与编辑表单 / 版本管理）。
- 设计规范：`docs/design/ui/ChenguangAgentDesign.md`；页面说明：`app/docs/02-Agent管理.md`。

### 3.2 页面清单

| 路由 | 页面 | 要点 |
|---|---|---|
| `/agents` | Agent 列表 | 搜索/筛选（状态、类型）、卡片/表格视图切换、分页 |
| `/agents/create` | 创建 Agent | 名称、描述、类型、模型选择（下拉来自 models）、系统提示词、工具/知识库绑定 |
| `/agents/:id` | Agent 详情 | 基本信息、配置摘要、运行状态、操作（编辑、启停、测试、版本、监控） |
| `/agents/:id/edit` | 编辑 Agent | 同创建表单回填 |
| `/agents/:id/test` | 测试对话 | 对话式调试页（前端 Mock/占位） |
| `/agents/:id/versions` | 版本管理 | 版本列表 + 发布 + 回滚 |
| `/agents/:id/monitor` | 运行监控 | 调用量/成功率/延迟等指标（前端展示） |

### 3.3 列表页线框（`/agents`）

```
┌──────────────────────────────────────────────────────────┐
│ Agent 管理                                [+ 创建 Agent]  │
│ [搜索名称____]  [状态 ▼]  [类型 ▼]   [卡片|表格]          │
├──────────────────────────────────────────────────────────┤
│ 名称        类型     模型          状态    成功率  操作     │
│ 客服助手    对话型   gpt-4o        运行中  98.2%  编辑 启停… │
│ 数据分析师  分析型   deepseek-chat 已停止 96.0%  编辑 启停… │
├──────────────────────────────────────────────────────────┤
│ 共 N 条                                      < 1 2 3 >  │
└──────────────────────────────────────────────────────────┘
```

### 3.4 版本管理线框（`/agents/:id/versions`）

```
┌──────────────────────────────────────────────────────────┐
│ 版本管理 · 客服助手                       [发布新版本]     │
├──────────────────────────────────────────────────────────┤
│ 版本号   变更说明           发布人    发布时间     操作     │
│ v3      优化回答风格         admin     今天 14:20  [当前]  │
│ v2      增加知识库检索       admin     昨天 10:05  [回滚]  │
│ v1      初始版本             admin     3 天前     [回滚]  │
└──────────────────────────────────────────────────────────┘
```

- 权限与按钮显隐：无权限码的按钮不渲染；有权限码但非 owner 时置灰（Tooltip「仅创建者或管理员可操作」）。
- 确认交互：删除/回滚使用 `AlertDialog` 二次确认。
- 响应式：≥1024px 表格视图；卡片视图 `grid-cols-3`（≥1280px）/ `grid-cols-2`。

---

## 4. 数据库设计

### 4.1 概念模型（类图）

```mermaid
classDiagram
    class Agent {
        +bigint id
        +string name
        +string description
        +string type
        +string status
        +bigint model_id
        +json config
        +float success_rate
        +int call_count_7d
        +string version
        +bigint created_by
    }
    class AgentVersion {
        +bigint id
        +bigint agent_id
        +string version
        +json config
        +string changelog
        +boolean is_current
        +string published_by
        +datetime published_at
    }
    class LLMModel {
        +bigint id
        +string name
    }
    class User {
        +bigint id
        +string username
    }

    Agent "1" -- "*" AgentVersion : 版本历史
    Agent "*" -- "0..1" LLMModel : model_id
    Agent "*" -- "0..1" User : created_by (owner)
    AgentVersion "*" -- "0..1" User : published_by
```

### 4.2 物理模型（ER 模型）

```mermaid
erDiagram
    agents ||--o{ agent_versions : "agent_id, ON DELETE CASCADE"
    models |o--o{ agents : "model_id, ON DELETE SET NULL"
    users |o--o{ agents : "created_by, ON DELETE SET NULL (V2)"

    agents {
        bigint id PK
        varchar name "VARCHAR(200)"
        text description
        varchar type "conversation/tool/analysis/creative/workflow"
        varchar status "active/inactive/error/draft"
        bigint model_id FK "可空"
        json config "模型参数/提示词/工具/知识库绑定"
        decimal success_rate "NUMERIC(5,2)"
        int call_count_7d
        varchar version "VARCHAR(50)，默认 v0.1"
        bigint created_by FK "V2: VARCHAR(100)→BIGINT，可空，SET NULL"
        datetime created_at
        datetime updated_at
    }
    agent_versions {
        bigint id PK
        bigint agent_id FK "ON DELETE CASCADE"
        varchar version "VARCHAR(50)"
        json config "该版本配置快照"
        varchar changelog
        boolean is_current
        varchar published_by "发布人用户名"
        datetime published_at
        datetime created_at
        datetime updated_at
    }
```

### 4.3 表结构说明

**agents**

| 字段 | 类型 | 约束 | 默认 | 说明 |
|---|---|---|---|---|
| `id` | BIGINT | PK, AUTO_INCREMENT | – | 主键（BaseModel） |
| `name` | VARCHAR(200) | NOT NULL | – | Agent 名称 |
| `description` | TEXT | NULL | – | 描述 |
| `type` | VARCHAR(50) | NOT NULL | – | 类型（`conversation/tool/analysis/creative/workflow`） |
| `status` | VARCHAR(50) | NOT NULL | `draft` | `active` / `inactive` / `error` / `draft` |
| `model_id` | BIGINT | NULL, FK → models.id (SET NULL), INDEX | – | 绑定模型 |
| `config` | JSON | NULL | – | 配置（模型参数、提示词、工具、知识库） |
| `success_rate` | NUMERIC(5,2) | NOT NULL | 0 | 近 7 天成功率（%） |
| `call_count_7d` | INT | NOT NULL | 0 | 近 7 天调用次数 |
| `version` | VARCHAR(50) | NOT NULL | `v0.1` | 当前版本号 |
| `created_by` | BIGINT | NULL, FK → users.id (SET NULL), INDEX | NULL | **V2 改造**：原 `VARCHAR(100)` 用户名 → 用户 id；NULL=公共资源 |
| `created_at` / `updated_at` | DATETIME | NOT NULL | – | BaseModel 时间戳 |

**agent_versions**

| 字段 | 类型 | 约束 | 默认 | 说明 |
|---|---|---|---|---|
| `id` | BIGINT | PK, AUTO_INCREMENT | – | 主键 |
| `agent_id` | BIGINT | NOT NULL, FK → agents.id (CASCADE), INDEX | – | 所属 Agent |
| `version` | VARCHAR(50) | NOT NULL | – | 版本号（`v1`、`v2`…） |
| `config` | JSON | NULL | – | 版本配置快照 |
| `changelog` | VARCHAR(500) | NULL | – | 变更说明 |
| `is_current` | BOOLEAN | NOT NULL | false | 是否当前版本 |
| `published_by` | VARCHAR(100) | NULL | – | 发布人用户名（展示用） |
| `published_at` | DATETIME | NULL | – | 发布时间 |
| `created_at` / `updated_at` | DATETIME | NOT NULL | – | BaseModel 时间戳 |

### 4.4 V2 迁移

1. `agents.created_by`：`VARCHAR(100) NULL` → `BIGINT NULL`，加 FK → `users.id` `ON DELETE SET NULL`、INDEX；按 username 回填为 `users.id`，找不到置 NULL（详见 rbac-plan §4.4）。
2. Read schema 新增 `created_by_name`（JOIN users 取 username，可空）；
3. 审计：`DELETE /agents/{id}` 写 `audit_logs`（`module=agent`）；
4. 权限拦截：按 §2.2 挂权限码与归属校验；
5. `AgentRead` 不新增权限字段；前端权限显隐由 `AuthContext` 提供。

---

## 5. 实施任务（无代码）

- [ ] **Task 1 — 权限码拦截**：`/agents` 路由按 §2.2 挂 `require_permission`（list/read → `agent:list`；create → `agent:create`；update/start/stop → `agent:edit`；delete → `agent:delete`；publish/rollback → `agent:publish`）。
- [ ] **Task 2 — 归属校验**：Service 层写操作（update/delete/start/stop/publish/rollback）调用归属判定，失败抛 `40302`；读路径不加。
- [ ] **Task 3 — created_by 迁移与展示**：按 §4.4 迁移 + `created_by_name`。
- [ ] **Task 4 — 审计**：`DELETE /agents/{id}` 成功写 `audit_logs`。
- [ ] **Task 5 — 前端权限显隐与回滚入参**：侧边栏菜单、按钮、路由守卫按权限码 + owner 显隐（Mock 全放行）；`rollbackAgent` 改发 `version_id`。
- [ ] **Task 6 — 回归**：按 §6 验收。

---

## 6. 验收标准

- [ ] 匿名访问 `/agents` → 401；`viewer` 访问列表/详情/版本 → 成功；`viewer` 调用任意写接口 → 40301。
- [ ] `operator` 对他人创建的 Agent edit/delete/start/stop/publish/rollback → 40302；对自己的 → 成功。
- [ ] 超管可操作任意 Agent；公共资源（`created_by IS NULL`）持对应权限码即可操作。
- [ ] 有 `agent:edit` 无 `agent:publish` 调用 publish → 40301。
- [ ] `start` 已运行 → 45002；`stop` 已停止 → 45003；`rollback` 不存在版本 → 45004。
- [ ] 删除 Agent 成功：`agent_versions` 级联清空，`audit_logs` 可查到 `delete/agent` 记录。
- [ ] 存量 Agent 的 `created_by` 已回填为 admin user_id，`created_by_name` 正确显示。
- [ ] 前端：`viewer` 不显示创建/编辑/删除/发布按钮；`operator` 对非自己 Agent 的操作按钮置灰。
