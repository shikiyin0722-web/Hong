# 智能助手模块计划书（assistant-plan.md）

> **基线**：`docs/prd/PROJECT_SPEC_V2.md` §6（用例三：智能助手，占位，二期实现）、§5.2（`assistant:use` 权限码）、§8（验收：气泡与占位面板）；`docs/PROJECT_SPEC.md`（V1 无此模块）。
> **文档定位**：只写设计文档（架构设计 / UI 设计 / 数据库设计），**不编写代码**。
> **关联**：授权机制见 [rbac-plan.md](rbac-plan.md)；二期会话数据复用见 [conversation-plan.md](conversation-plan.md)。

**Goal:** 智能助手（本期仅占位）：主布局右下角悬浮对话气泡（Shadcn UI）——点击展示「智能助手将在下一版本上线」占位面板 + 禁用态输入框；入口受独立权限码 `assistant:use` 控制（默认不给 `viewer`）；预留 3 个接口契约但**本期不注册（404）**；后端不写代码，前端不新建 service 文件。

**Architecture:** 前后端分离，本期只涉及前端主布局 `DashboardLayout` 的一个占位组件 `AssistantBubble`；权限来自 `AuthContext.hasPermission("assistant:use")`；后端无 `src/modules/assistant`、无路由注册、无表结构变更。

**Tech Stack:** React 19 / TypeScript / Vite 7 / Shadcn UI (Radix)（Popover / Button / Input）/ Tailwind CSS v4 / lucide-react；后端 FastAPI（本期不新增代码）。

**Spec:** `docs/prd/PROJECT_SPEC_V2.md`（§6）

## 全局约束（Global Constraints）

- 前后端分离，非单体；前端仅 PC Web；统一 `/api/v1` 前缀（预留契约沿用）。
- 权限码：`assistant:use`；精确匹配；seed 中包含，默认**不给** `viewer`，`operator` / `admin` / `super_admin` 拥有；超管 `permission_codes=["*"]` 视为拥有。
- 本期范围：**只做形态定义与入口占位**；不实现对话能力；不引入任何后端代码；前端只加占位组件，不新建 service 文件。
- 预留接口本期 **404 未注册**（仅定义契约），不得提前注册空实现。
- 本计划书只产出文档，不写代码。

## 审查重点（Review Focus）

- 入口显隐：无 `assistant:use`（含 `viewer`）登录后右下角**不渲染气泡**；持 `assistant:use` 或超管可见；Mock 模式全放行可见。
- 占位面板内容：点击气泡展示「智能助手将在下一版本上线」+ **禁用态输入框**；输入框不可输入、无发送行为、不发起任何网络请求。
- 预留接口：`POST /api/v1/assistant/sessions` 等 3 个路径本期必须返回 **404**（路由未注册，不是 200 空壳、不是 401/405）。
- 权限隔离：`assistant:use` 独立于 `analytics:view`——只给某人 `analytics:view` 不显示气泡；只给 `assistant:use` 不因此获得统计访问。
- 不新增 service 文件：`app/src/services/` 不出现 `assistant.ts`；占位组件不 import `apiClient`。
- 布局回归：气泡浮层不遮挡侧边栏、不遮挡内容区操作按钮、不改变既有页面滚动与弹窗行为（z-index 低于 Modal/Dialog）。
- 二期预告非本期验收：多轮对话、Agent/知识库路由、SSE 流式、落到 `conversations` 表、token 计入统计。

---

## 1. 模块概述

| 项 | 内容 |
|---|---|
| 负责 | 全站右下角悬浮入口气泡 + 占位面板（仅形态定义） |
| 后端模块 | **无**（本期不建 `src/modules/assistant`，不注册路由） |
| 前端落点 | `DashboardLayout` 内新增占位组件（如 `app/src/components/assistant/AssistantBubble.tsx`），挂载于主布局 |
| 前端路由 | 无独立路由（悬浮于所有登录后页面） |
| 权限码 | `assistant:use` |
| PRD 条款 | §6（本模块全部）、§8 智能助手验收 |

---

## 2. 架构设计

### 2.1 后端架构（本期不建）

- 本期**不创建** `src/modules/assistant`，不注册任何 `/api/v1/assistant/*` 路由。
- 权限码 `assistant:use` 仅由 seed 写入 `permissions`（`module='assistant'`）并分配给 `admin` / `operator` / `super_admin`（默认不给 `viewer`），用于前端入口显隐；后端本期无对应接口需要校验。

### 2.2 预留接口契约（本期不注册，仅定义）

| 方法 | 路径 | 契约说明 | 本期状态 |
|---|---|---|---|
| POST | `/api/v1/assistant/sessions` | 创建会话 → `{ session_id }` | 未注册 → 404 |
| POST | `/api/v1/assistant/sessions/{id}/messages` | 发消息（二期支持 SSE 流式输出） | 未注册 → 404 |
| GET | `/api/v1/assistant/sessions/{id}` | 会话详情与历史 | 未注册 → 404 |

> 以上路径、方法、响应形态为二期实施约定，本期仅文档记录。

### 2.3 错误码

本期无后端接口，无业务错误码。预留（二期）：会话不存在、消息内容为空等；待二期需求补充。

### 2.4 前端架构

| 文件 | 说明 |
|---|---|
| `app/src/components/assistant/AssistantBubble.tsx`（新增，占位组件） | 右下角悬浮气泡按钮 + Shadcn `Popover` 占位面板（标题、文案「智能助手将在下一版本上线」、禁用输入框与禁用发送按钮） |
| `app/src/layouts/DashboardLayout.tsx`（修改） | 挂载 `AssistantBubble`；渲染条件：`useAuth().hasPermission("assistant:use")` |
| `app/src/contexts/AuthContext.tsx`（见 rbac-plan） | 提供 `hasPermission`；Mock 模式恒 true |
| 不新增 | `app/src/services/assistant.ts`（不新建 service 文件，占位组件不调用 `apiClient`） |

- 状态：`open`（面板开关），本地组件 state；无业务数据请求。
- 视觉：圆形悬浮按钮（48px，主色 `#2C3E50` / 强调 `#EFA47F`，`MessageCircle` 图标），固定 `right-6 bottom-6`；面板宽 320px、高约 360px，头部标题「智能助手」，内容区占位文案 + 禁用输入框，底部禁用发送按钮。

---

## 3. UI 设计（页面设计）

### 3.1 静态原型与设计规范

- 静态原型：无独立页面原型（悬浮于 `docs/ui/v1_dashboard.html` ~ `v9_system.html` 右下角）；设计规范 `docs/design/ui/ChenguangAgentDesign.md`（主色 `#2C3E50`、强调 `#EFA47F`、辅助 `#1ABC9C`、卡片圆角 4px、阴影层级）。
- 参考 `app/docs/布局设计说明.md`：主布局浮层 z-index 低于 Dialog/AlertDialog。

### 3.2 入口与占位面板线框

**收起态（持权限时全站可见）**

```
┌──────────────────────────────────────────────────────────┐
│ 内容区 ...                                               │
│                                                          │
│                                                ╭───────╮ │
│                                                │  💬   │ │ ← 48px 悬浮气泡
│                                                ╰───────╯ │
└──────────────────────────────────────────────────────────┘
```

**展开态（点击气泡后）**

```
                                        ┌──────────────────────┐
                                        │ 智能助手          [×] │
                                        ├──────────────────────┤
                                        │                      │
                                        │   🤖                 │
                                        │ 智能助手将在下一版本   │
                                        │ 上线，敬请期待         │
                                        │                      │
                                        ├──────────────────────┤
                                        │ [ 输入消息…（禁用）  ] │
                                        │            [ 发送(禁用)]│
                                        └──────────────────────┘
```

### 3.3 组件与交互

| 元素 | 行为 | 权限/状态 |
|---|---|---|
| 悬浮气泡 | 点击切换面板开/关 | 仅 `hasPermission("assistant:use")` 时渲染；无权限不渲染 |
| 占位文案 | 静态文案「智能助手将在下一版本上线」 | 恒为不可操作 |
| 输入框 | `disabled`，placeholder「输入消息…」 | 不可输入、不聚焦、不发送请求 |
| 发送按钮 | `disabled` | 点击无效果 |
| 关闭按钮 / 点击外部 | 关闭面板 | `Popover` 默认行为 |

- 占位面板不调用任何接口；无加载态/错误态。
- 响应式：面板宽度 ≤ 视口宽度 - 32px，小屏（<640px）自动贴右。
- 权限可见性：`viewer` 及无 `assistant:use` 用户看不到气泡（不置灰、直接不渲染）；Mock 模式全放行。

### 3.4 二期界面预告（非本期验收）

- 真实多轮对话面板（消息气泡、滚动区、流式输出状态、来源引用/Agent 路由标签）；历史会话入口；新建会话按钮。

---

## 4. 数据库设计

### 4.1 概念模型（类图）

本期**无数据表、无模型变更**。以下为二期规划实体（仅用于说明归属，本期不建表）：

```mermaid
classDiagram
    class AssistantSession {
        <<二期规划，本期不建>>
        +bigint id
        +bigint user_id
        +bigint conversation_id
        +string title
        +datetime created_at
    }
    class Conversation {
        +bigint id
        +string agent_name
        +string status
        +int total_tokens
        +decimal total_cost
        +datetime started_at
    }
    class User {
        +bigint id
        +string username
    }

    AssistantSession "*" -- "0..1" User : user_id
    AssistantSession "1" -- "0..1" Conversation : 复用 conversations 表（二期）
```

- 权限码 `assistant:use` 复用既有 `permissions` 表（`code='assistant:use'`, `module='assistant'`），由 rbac-plan 的 seed 写入，本期无新表。

### 4.2 物理模型（ER 模型）

本期**无物理模型变更**。二期规划：智能助手对话记录复用 `conversations / conversation_turns / turn_trace_steps / conversation_annotations`（见 conversation-plan §4），通过 `conversations.agent_name` 标识来源，不新建助手专属表；`permissions` 表中新增一行 `assistant:use`。

```mermaid
erDiagram
    users ||--o{ conversations : "user_id（二期复用）"

    permissions {
        bigint id PK
        varchar code UK "assistant:use"
        varchar name
        varchar module "assistant"
    }
    conversations {
        bigint id PK
        bigint user_id FK
        varchar agent_name
        int total_tokens
        decimal total_cost
        datetime started_at
    }
```

### 4.3 表结构说明

| 表 | 本期变更 |
|---|---|
| 无新表 | 本期不引入任何数据库表或字段变更 |
| `permissions` | 仅数据行（seed）：`code='assistant:use'`、`name='使用智能助手'`、`module='assistant'`，分配给 `admin/operator/super_admin` 角色，不分配 `viewer` |

### 4.4 V2 迁移

- 无表结构迁移；`init_data.py` seed 中包含 `assistant:use` 权限码（幂等），归属 `admin` / `operator` 角色（见 rbac-plan §2.3 内置角色表）。
- 前端新增占位组件 + `DashboardLayout` 挂载；不新建 service 文件，不接后端。
- 预留接口不注册，确保 `POST /api/v1/assistant/sessions` 返回 404。

---

## 5. 实施任务（无代码）

- [ ] **Task 1 — 权限码 seed**：`permissions` 表写入 `assistant:use`（`module='assistant'`），分配给 `super_admin/admin/operator`，不分配给 `viewer`（与 rbac-plan 同步）。
- [ ] **Task 2 — 占位组件**：新增 `AssistantBubble`（Shadcn `Popover` + 禁用输入框 + 占位文案），不调用任何接口。
- [ ] **Task 3 — 布局挂载与权限**：`DashboardLayout` 中按 `hasPermission("assistant:use")` 条件渲染；Mock 模式放行。
- [ ] **Task 4 — 验收**：按 §6 验证（含 404 与无气泡）。

---

## 6. 验收标准（对应 PRD §8 智能助手）

- [ ] 持 `assistant:use` 的用户（`admin`/`operator`/超管）在任何登录后页面右下角看到悬浮气泡。
- [ ] 点击气泡展示占位面板：「智能助手将在下一版本上线」+ 禁用态输入框与禁用发送按钮；无任何网络请求。
- [ ] `viewer`（无 `assistant:use`）登录后不显示气泡；只给 `analytics:view` 不显示。
- [ ] `POST /api/v1/assistant/sessions`、`POST /api/v1/assistant/sessions/{id}/messages`、`GET /api/v1/assistant/sessions/{id}` 本期返回 **404**（路由未注册）。
- [ ] `app/src/services/` 无 `assistant.ts`；后端无 `src/modules/assistant`；本期无新增表/字段。
- [ ] 气泡与占位面板不影响既有页面布局、滚动与弹窗层级。
