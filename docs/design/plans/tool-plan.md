# 工具管理模块计划书（tool-plan.md）

> **基线**：`docs/prd/PROJECT_SPEC_V2.md` §5（`tool:*` 权限码 + 归属校验）、§5.6（审计：delete）、§7（`tools.created_by` 改造）；`docs/PROJECT_SPEC.md`；`app/docs/06-工具管理.md`。
> **文档定位**：只写设计文档（架构设计 / UI 设计 / 数据库设计），**不编写代码**。
> **关联**：授权机制见 [rbac-plan.md](rbac-plan.md)；Agent 绑定工具见 [agent-plan.md](agent-plan.md)。

**Goal:** 工具管理：工具注册（CRUD）、启用/禁用、在线测试；V2 接入 `tool:*` 权限码与归属校验，`tools.created_by` 由用户名改造为 `users.id`。

**Architecture:** 前后端分离。后端 `src/modules/tool`（五件套）；API 层挂 `require_permission("tool:*")`，Service 层写操作做归属校验；前端 `app/src/pages/tools/*` + `app/src/services/{api,mock}/tool.ts`。

**Tech Stack:** React 19 / TypeScript / Vite 7 / React Router v7 / Shadcn UI (Radix) / Tailwind CSS v4 / lucide-react；FastAPI / SQLAlchemy 2.0 async / Pydantic v2 / Alembic。

**Spec:** `docs/prd/PROJECT_SPEC_V2.md`

## 全局约束（Global Constraints）

- 前后端分离，非单体；前端仅 PC Web；统一 `/api/v1` 前缀、`ResponseSchema`、`PageResult`、`BizException`。
- 权限码：`tool:list` `tool:create` `tool:edit` `tool:delete` `tool:test`；精确匹配；持任一 `tool:*` 隐式拥有 `tool:list`。
- 两层授权（方案 A）：读接口仅权限码；写接口（update/delete/enable/disable/test）需 owner（`created_by == user.id`）或超管，否则 `40302`；`created_by IS NULL` 为公共资源。
- 路由前缀：`/api/v1/tools`。
- 审计：`DELETE /tools/{id}` 成功写 `audit_logs`（`action=delete, module=tool`）。
- 本计划书只产出文档，不写代码。

## 审查重点（Review Focus）

- 归属边界：`operator` 对他人创建的工具 update/delete/enable/disable/test → 40302；自己的成功；超管任意成功；公共资源持权限码即可。
- 读放开：`viewer` 可查看全部工具列表与详情（含他人创建），不做范围裁剪。
- 权限码与动作：enable/disable 归 `tool:edit`；`test` 归 `tool:test`；只有 `tool:edit` 无 `tool:test` 调 `POST /tools/{id}/test` → `40301`；无 `tool:edit` 启停 → `40301`。
- 测试接口失败（外部工具调用异常）：返回业务失败结果（`ToolTestResponse` 含 success=false/error），不抛 500；权限拒绝仍优先于执行。
- 工具名唯一：`name` 冲突 → `44001`；工具不存在 → `44002`。
- 启停幂等性：对已启用工具再次 enable / 已禁用再次 disable 不报错（状态保持），不改变业务结果。
- 存量工具 `created_by` 为用户名，迁移按 username 回填 `users.id`，找不到 → NULL。
- `config` 中可能含密钥（如第三方 API Key）：响应中敏感值脱敏；更新时未修改则不覆盖。

---

## 1. 模块概述

| 项 | 内容 |
|---|---|
| 负责 | 工具注册（列表/详情/创建/编辑/删除）、启用/禁用、在线测试 |
| 后端模块 | `src/modules/tool` |
| 前端路由 | `/tools`、`/tools/create`、`/tools/:id` |
| 权限码 | `tool:list` `tool:create` `tool:edit` `tool:delete` `tool:test` |
| PRD 条款 | §5.2、§5.3、§5.6、§7 |

---

## 2. 架构设计

### 2.1 后端架构

```
src/modules/tool/
├── api.py        # /api/v1/tools；挂 get_current_user + require_permission
├── service.py    # 业务逻辑 + 归属校验（写操作）+ 审计写入
├── repository.py # Tool 数据访问
├── model.py      # ORM：Tool(tools)
└── schema.py     # Pydantic v2：ToolCreate/Update/Read、ToolTestRequest/Response
```

- `tools.created_by` V2 改造为 `BIGINT NULL` FK → `users.id`（`ON DELETE SET NULL`）。
- `config`（连接配置）与 `function_definition`（Function Calling 定义）为 JSON 存储。

### 2.2 接口清单

| 方法 | 路径 | 说明 | V2 鉴权 | 归属校验 |
|---|---|---|---|---|
| POST | `/api/v1/tools` | 注册工具（`created_by = current_user.id`） | `tool:create` | – |
| GET | `/api/v1/tools` | 分页列表（`page/page_size/keyword`；V2 扩展筛选参数 type/status） | `tool:list` | 无（读放开） |
| GET | `/api/v1/tools/{tool_id}` | 详情 | `tool:list` | 无 |
| PUT | `/api/v1/tools/{tool_id}` | 更新工具 | `tool:edit` | ✔ → 40302 |
| DELETE | `/api/v1/tools/{tool_id}` | 删除工具 | `tool:delete` | ✔ → 40302 |
| POST | `/api/v1/tools/{tool_id}/enable` | 启用工具 | `tool:edit` | ✔ → 40302 |
| POST | `/api/v1/tools/{tool_id}/disable` | 禁用工具 | `tool:edit` | ✔ → 40302 |
| POST | `/api/v1/tools/{tool_id}/test` | 测试工具（`{input}`） | `tool:test` | ✔ → 40302 |

### 2.3 错误码

| 业务码 | message | 触发 |
|---|---|---|
| `44001` | 工具 '{name}' 已存在 | 创建/更新工具名唯一冲突 |
| `44002` | 工具不存在 | 详情/更新/删除/启停/测试查不到 |
| `40301` | 无权限 | 缺权限码 |
| `40302` | 无权限操作该资源 | 写操作非 owner 且非超管 |

### 2.4 前端架构

| 文件 | 说明 |
|---|---|
| `app/src/pages/tools/ToolList.tsx` / `ToolCreate.tsx` / `ToolDetail.tsx` | 页面 |
| `app/src/services/api/tool.ts` | `getTools/getTool/createTool/updateTool/deleteTool/enableTool/disableTool/testTool` |
| `app/src/services/tool.ts` | Mock/API 切换 |
| `app/src/services/types/tool.ts` | `Tool / ToolTestResponse` 类型 |
| `app/src/App.tsx` | 路由见 §1 |

- 权限显隐：「工具管理」菜单需 `tool:list`；「注册工具」需 `tool:create`；编辑/启停需 `tool:edit` 且 owner；删除需 `tool:delete` 且 owner；测试需 `tool:test` 且 owner；非 owner 的写操作按钮置灰。
- 类型：`builtin` / `http_api` / `custom_function`；表单按类型切换配置字段。

---

## 3. UI 设计（页面设计）

### 3.1 静态原型与设计规范

- 静态原型：`docs/ui/v6_tools.html`（工具列表 / 注册表单 / 测试面板）。
- 设计规范：`docs/design/ui/ChenguangAgentDesign.md`；页面说明：`app/docs/06-工具管理.md`。

### 3.2 页面清单

| 路由 | 页面 | 要点 |
|---|---|---|
| `/tools` | 工具列表 | 搜索/类型/状态筛选、分页、状态开关（启用/禁用）、注册入口 |
| `/tools/create` | 注册工具 | 名称、描述、类型、配置（JSON/表单）、Function Calling 定义（JSON） |
| `/tools/:id` | 工具详情 | 基本信息、配置摘要、Function 定义、调用统计（近 7 天调用数/成功率/平均延迟）、测试面板 |

### 3.3 列表页线框（`/tools`）

```
┌──────────────────────────────────────────────────────────────┐
│ 工具管理                                      [+ 注册工具]    │
│ [搜索工具名____]  [类型 ▼]  [状态 ▼]                         │
├──────────────────────────────────────────────────────────────┤
│ 名称        类型             描述              状态     7日调用  操作   │
│ web_search  http_api         联网搜索          启用 ●   1,204   详情…  │
│ sql_query   custom_function  执行只读 SQL      禁用 ○   88      详情…  │
├──────────────────────────────────────────────────────────────┤
│ 共 N 条                                          < 1 2 >   │
└──────────────────────────────────────────────────────────────┘
```

### 3.4 工具详情 / 测试面板（`/tools/:id`）

```
┌──────────────────────────────────────────────────────────────┐
│ web_search · http_api                        [编辑] [禁用]     │
├──────────────────────────────────────────────────────────────┤
│ 调用统计：7日调用 1,204 | 成功率 97.8% | 平均延迟 420ms      │
│ Function 定义（JSON 预览）                                    │
│ ┌──────────────────────────────────────────────────────────┐ │
│ │ { "name": "web_search", "parameters": { ... } }           │ │
│ └──────────────────────────────────────────────────────────┘ │
│ 在线测试： [输入参数 JSON____________]  [执行测试]            │
│ 结果： ✓ success | 耗时 380ms | output: {...}                │
└──────────────────────────────────────────────────────────────┘
```

- 启用/禁用：Switch 组件，切换调用 enable/disable 接口；无 `tool:edit` 时禁用开关不可操作。
- 测试：无 `tool:test` 或非 owner 时不显示测试面板。

---

## 4. 数据库设计

### 4.1 概念模型（类图）

```mermaid
classDiagram
    class Tool {
        +bigint id
        +string name
        +string description
        +string type
        +string status
        +json config
        +json function_definition
        +int call_count_7d
        +float success_rate
        +int avg_latency
        +bigint created_by
    }
    class User {
        +bigint id
        +string username
    }
    class Agent {
        +bigint id
        +string name
    }

    Tool "*" -- "0..1" User : created_by (owner)
    Tool "*" -- "*" Agent : config 内工具绑定
```

### 4.2 物理模型（ER 模型）

```mermaid
erDiagram
    users |o--o{ tools : "created_by, ON DELETE SET NULL (V2)"

    tools {
        bigint id PK
        varchar name "VARCHAR(200), UNIQUE"
        text description
        varchar type "builtin/http_api/custom_function"
        varchar status "enabled/disabled/error，默认 disabled"
        json config
        json function_definition
        int call_count_7d
        decimal success_rate "NUMERIC(5,2)"
        int avg_latency
        bigint created_by FK "V2: VARCHAR(100)→BIGINT，可空，SET NULL"
        datetime created_at
        datetime updated_at
    }
```

### 4.3 表结构说明

**tools**

| 字段 | 类型 | 约束 | 默认 | 说明 |
|---|---|---|---|---|
| `id` | BIGINT | PK | – | 主键 |
| `name` | VARCHAR(200) | NOT NULL, UNIQUE | – | 工具名称 |
| `description` | TEXT | NULL | – | 描述 |
| `type` | VARCHAR(50) | NOT NULL | – | 类型（`builtin/http_api/custom_function`） |
| `status` | VARCHAR(50) | NOT NULL | `disabled` | `enabled` / `disabled` / `error` |
| `config` | JSON | NULL | – | 连接/执行配置（可能含密钥，响应脱敏） |
| `function_definition` | JSON | NULL | – | Function Calling 定义 |
| `call_count_7d` | INT | NOT NULL | 0 | 近 7 天调用次数 |
| `success_rate` | NUMERIC(5,2) | NOT NULL | 0 | 近 7 天成功率（%） |
| `avg_latency` | INT | NOT NULL | 0 | 平均延迟（ms） |
| `created_by` | BIGINT | NULL, FK → users.id (SET NULL), INDEX | NULL | **V2 改造**：原 VARCHAR(100) 用户名 → 用户 id |
| `created_at` / `updated_at` | DATETIME | NOT NULL | – | 时间戳 |

### 4.4 V2 迁移

1. `tools.created_by`：`VARCHAR(100) NULL` → `BIGINT NULL`，加 FK → `users.id` `ON DELETE SET NULL`、INDEX；按 username 回填，找不到置 NULL。
2. Read schema 新增 `created_by_name`（JOIN users，展示用）。
3. 审计：`DELETE /tools/{id}` 写 `audit_logs`（`module=tool`）。
4. 权限拦截：按 §2.2 挂权限码 + 归属校验。

---

## 5. 实施任务（无代码）

- [ ] **Task 1 — 权限码拦截**：`/tools` 路由按 §2.2 挂 `require_permission`。
- [ ] **Task 2 — 归属校验**：Service 写操作（update/delete/enable/disable/test）加 owner 判定 → `40302`；读路径不加。
- [ ] **Task 3 — created_by 迁移与展示**：按 §4.4 迁移 + `created_by_name`。
- [ ] **Task 4 — 审计**：删除工具写 `audit_logs`。
- [ ] **Task 5 — 敏感配置脱敏**：`config` 中密钥字段响应脱敏，更新未改不覆盖。
- [ ] **Task 6 — 前端权限显隐**：菜单/按钮/启停开关/测试面板按权限码 + owner 显隐。
- [ ] **Task 7 — 回归验收**：按 §6。

---

## 6. 验收标准

- [ ] 匿名访问 `/tools` → 401；`viewer` 读成功、写 40301。
- [ ] `operator` 对他人工具的 update/delete/enable/disable/test → 40302；自己的成功；公共资源持权限码即可；超管任意成功。
- [ ] 有 `tool:edit` 无 `tool:test` 调 test → 40301；有 `tool:test` 无 `tool:edit` 调 enable → 40301。
- [ ] 工具重名 → 44001；不存在 → 44002；外部执行失败返回业务失败结果而非 500。
- [ ] 删除工具后 `audit_logs` 有 `delete/tool` 记录。
- [ ] 存量工具 `created_by` 已回填 admin user_id，`created_by_name` 正确。
- [ ] 前端：`viewer` 无注册/编辑/删除/启停/测试入口；非 owner 写操作置灰。
