# Prompt 管理模块计划书（prompt-plan.md）

> **基线**：`docs/prd/PROJECT_SPEC_V2.md` §5（`prompt:*` 权限码 + 归属校验）、§5.6（审计：delete）、§7（`prompts.created_by` 改造）；`docs/PROJECT_SPEC.md`；`app/docs/04-Prompt管理.md`。
> **文档定位**：只写设计文档（架构设计 / UI 设计 / 数据库设计），**不编写代码**。
> **关联**：授权机制见 [rbac-plan.md](rbac-plan.md)。

**Goal:** Prompt 管理：Prompt 模板的 CRUD、版本发布、版本列表与回滚；V2 接入 `prompt:*` 权限码与归属校验，`prompts.created_by` 由用户名改造为 `users.id`。

**Architecture:** 前后端分离。后端 `src/modules/prompt`（五件套）；API 层挂 `require_permission("prompt:*")`，Service 层写操作做归属校验；前端 `app/src/pages/prompts/*` + `app/src/services/{api,mock}/prompt.ts`。

**Tech Stack:** React 19 / TypeScript / Vite 7 / React Router v7 / Shadcn UI (Radix) / Tailwind CSS v4 / lucide-react；FastAPI / SQLAlchemy 2.0 async / Pydantic v2 / Alembic。

**Spec:** `docs/prd/PROJECT_SPEC_V2.md`

## 全局约束（Global Constraints）

- 前后端分离，非单体；前端仅 PC Web；统一 `/api/v1` 前缀、`ResponseSchema`、`PageResult`、`BizException`。
- 权限码：`prompt:list` `prompt:create` `prompt:edit` `prompt:delete` `prompt:publish`；精确匹配；持任一 `prompt:*` 隐式拥有 `prompt:list`。
- 两层授权（方案 A）：读接口仅权限码；写接口（update/delete/publish/rollback）需 owner（`created_by == user.id`）或超管，否则 `40302`；`created_by IS NULL` 为公共资源。
- 审计：`DELETE /prompts/{id}` 成功写 `audit_logs`（`action=delete, module=prompt`）。
- 本计划书只产出文档，不写代码。

## 审查重点（Review Focus）

- 归属边界：`operator` 对他人创建的 Prompt update/publish/rollback/delete → 40302；对自己的成功；超管任意成功；公共资源持权限码即可。
- 读放开：`viewer` 可查看全部 Prompt 列表、详情、版本列表（含他人创建），不做数据范围裁剪。
- 权限码与动作：有 `prompt:edit` 无 `prompt:publish` 的用户调用 publish/rollback → `40301`；publish 会生成新版本快照并把旧版本 `is_current` 置 false。
- 删除 Prompt 级联删除其 `prompt_versions`；回滚不存在的版本号 → `42002`；回滚后 `prompts.version/content` 与目标版本一致且 `is_current` 唯一。
- 存量 Prompt 的 `created_by` 为用户名，迁移时按 username 回填 `users.id`，找不到 → NULL。
- 变量提取：`variables` 与正文中 `{{变量}}` 一致性由前端提示、后端保存时不强校验（避免因误报阻断保存）。

---

## 1. 模块概述

| 项 | 内容 |
|---|---|
| 负责 | Prompt 列表/详情/创建/编辑/删除、发布版本、版本列表、版本回滚 |
| 后端模块 | `src/modules/prompt` |
| 前端路由 | `/prompts`、`/prompts/create`、`/prompts/:id/edit`、`/prompts/:id/versions` |
| 权限码 | `prompt:list` `prompt:create` `prompt:edit` `prompt:delete` `prompt:publish` |
| PRD 条款 | §5.2、§5.3、§5.6、§7 |

---

## 2. 架构设计

### 2.1 后端架构

```
src/modules/prompt/
├── api.py        # /api/v1/prompts；挂 get_current_user + require_permission
├── service.py    # 业务逻辑 + 归属校验（写操作）+ 审计写入
├── repository.py # Prompt / PromptVersion 数据访问
├── model.py      # ORM：Prompt(prompts) / PromptVersion(prompt_versions)
└── schema.py     # Pydantic v2：PromptCreate/Update/Read、PromptVersionRead、Publish/Rollback 入参
```

- `prompts.created_by` V2 改造为 `BIGINT NULL` FK → `users.id`（`ON DELETE SET NULL`）。
- `prompt_versions.prompt_id` → `prompts.id`（`ON DELETE CASCADE`）。
- `prompts.variables` / `prompts.tags` 为 JSON 存储；`prompt_versions` 保存正文快照。

### 2.2 接口清单

| 方法 | 路径 | 说明 | V2 鉴权 | 归属校验 |
|---|---|---|---|---|
| POST | `/api/v1/prompts` | 创建 Prompt（`created_by = current_user.id`） | `prompt:create` | – |
| GET | `/api/v1/prompts` | 分页列表（`page/page_size/keyword`；V2 扩展筛选参数 category/status） | `prompt:list` | 无（读放开） |
| GET | `/api/v1/prompts/{prompt_id}` | 详情 | `prompt:list` | 无 |
| PUT | `/api/v1/prompts/{prompt_id}` | 更新（不自动建版本） | `prompt:edit` | ✔ → 40302 |
| DELETE | `/api/v1/prompts/{prompt_id}` | 删除（级联版本） | `prompt:delete` | ✔ → 40302 |
| POST | `/api/v1/prompts/{prompt_id}/publish` | 发布新版本（`{changelog}`） | `prompt:publish` | ✔ → 40302 |
| GET | `/api/v1/prompts/{prompt_id}/versions` | 版本列表 | `prompt:list` | 无 |
| POST | `/api/v1/prompts/{prompt_id}/rollback` | 回滚版本（`{version_id}`） | `prompt:publish` | ✔ → 40302 |

> 回滚入参契约：后端 `RollbackRequest` 为 `version_id: int`（版本记录 ID）；现状前端 `services/api/prompt.ts` 发送 `{version}`（版本号），**V2 统一为 `version_id`**，前端 service 与版本页调用同步改造（列入前端改造点，见 §2.4）。

### 2.3 错误码

| 业务码 | message | 触发 |
|---|---|---|
| `42001` | Prompt 不存在 | 详情/更新/删除/发布/回滚查不到（`get_versions` 现不校验主体存在） |
| `42002` | 版本不存在 | `rollback` 指定的 `version_id` 不存在/不属于该 Prompt |
| `40301` | 无权限 | 缺权限码 |
| `40302` | 无权限操作该资源 | 写操作非 owner 且非超管 |

### 2.4 前端架构

| 文件 | 说明 |
|---|---|
| `app/src/pages/prompts/PromptList.tsx` / `PromptCreate.tsx` / `PromptEdit.tsx` / `PromptVersions.tsx` | 页面 |
| `app/src/services/api/prompt.ts` | `getPrompts/getPrompt/createPrompt/updatePrompt/deletePrompt/publishPrompt/getPromptVersions/rollbackPrompt` |
| `app/src/services/prompt.ts` | Mock/API 切换 |
| `app/src/services/types/prompt.ts` | `Prompt / PromptVersion` 类型 |
| `app/src/App.tsx` | 路由见 §1 |

- 权限显隐：「Prompt管理」菜单需 `prompt:list`；「创建 Prompt」需 `prompt:create`；编辑需 `prompt:edit`；发布/回滚需 `prompt:publish`；删除需 `prompt:delete`；非 owner 的操作按钮置灰。
- 编辑器：正文 textarea + 变量高亮提示 + 变量列表（`{{name}}` 提取展示）。
- **前端改造点**：`services/api/prompt.ts` 的 `rollbackPrompt(id, version)` 入参改为 `version_id`（发送 `{ version_id: <版本记录 ID> }`）；版本页回滚传所选版本行的 `id`。

---

## 3. UI 设计（页面设计）

### 3.1 静态原型与设计规范

- 静态原型：`docs/ui/v4_prompts.html`（Prompt 列表 / 编辑与变量面板 / 版本历史）。
- 设计规范：`docs/design/ui/ChenguangAgentDesign.md`；页面说明：`app/docs/04-Prompt管理.md`。

### 3.2 页面清单

| 路由 | 页面 | 要点 |
|---|---|---|
| `/prompts` | Prompt 列表 | 搜索、分类筛选、状态筛选、分页、创建入口 |
| `/prompts/create` | 创建 Prompt | 名称、描述、分类、标签、正文、变量、状态 |
| `/prompts/:id/edit` | 编辑 Prompt | 同创建表单回填 + 发布新版本入口 |
| `/prompts/:id/versions` | 版本历史 | 版本列表、当前版本标记、回滚 |

### 3.3 列表页线框（`/prompts`）

```
┌──────────────────────────────────────────────────────────────┐
│ Prompt 管理                                   [+ 创建 Prompt] │
│ [搜索名称____]  [分类 ▼]  [状态 ▼]                           │
├──────────────────────────────────────────────────────────────┤
│ 名称          分类     版本   状态     更新人   更新时间  操作  │
│ 客服系统提示  对话     v3     已发布   admin    今天     编辑… │
│ 数据分析模板  分析     v1     草稿     admin    昨天     编辑… │
├──────────────────────────────────────────────────────────────┤
│ 共 N 条                                          < 1 2 >   │
└──────────────────────────────────────────────────────────────┘
```

### 3.4 编辑页线框（`/prompts/:id/edit`）

```
┌──────────────────────────────────────────────────────────────┐
│ 编辑 Prompt · 客服系统提示               [版本历史] [保存]    │
├──────────────────────────────────────────────────────────────┤
│ 名称 [[客服系统提示______]]  分类 [对话 ▼]  标签 [+ 添加]     │
│ ┌────────────────────────────────────┐ ┌──────────────────┐ │
│ │ 正文（支持 {{变量}}）               │ │ 变量               │ │
│ │ 你是{{role}}助手，请回答…           │ │ role              │ │
│ │                                    │ │ question          │ │
│ └────────────────────────────────────┘ └──────────────────┘ │
│ [发布新版本]                                                  │
└──────────────────────────────────────────────────────────────┘
```

- 发布弹窗：输入 changelog 后确认，成功后刷新版本列表。
- 回滚：`AlertDialog` 二次确认，目标版本存在则成功，不存在返回 42002 提示。

---

## 4. 数据库设计

### 4.1 概念模型（类图）

```mermaid
classDiagram
    class Prompt {
        +bigint id
        +string name
        +string description
        +string category
        +json tags
        +text content
        +json variables
        +string version
        +string status
        +bigint created_by
    }
    class PromptVersion {
        +bigint id
        +bigint prompt_id
        +string version
        +text content
        +string changelog
        +boolean is_current
        +string published_by
        +datetime published_at
    }
    class User {
        +bigint id
        +string username
    }

    Prompt "1" -- "*" PromptVersion : 版本历史
    Prompt "*" -- "0..1" User : created_by (owner)
    PromptVersion "*" -- "0..1" User : published_by
```

### 4.2 物理模型（ER 模型）

```mermaid
erDiagram
    prompts ||--o{ prompt_versions : "prompt_id, ON DELETE CASCADE"
    users |o--o{ prompts : "created_by, ON DELETE SET NULL (V2)"

    prompts {
        bigint id PK
        varchar name "VARCHAR(200)"
        varchar description "VARCHAR(500)"
        varchar category "默认 general"
        json tags
        text content
        json variables
        varchar version "VARCHAR(50)，默认 v0.1"
        varchar status "draft/published，默认 draft"
        bigint created_by FK "V2: VARCHAR(100)→BIGINT，可空，SET NULL"
        datetime created_at
        datetime updated_at
    }
    prompt_versions {
        bigint id PK
        bigint prompt_id FK "ON DELETE CASCADE"
        varchar version "VARCHAR(50)"
        text content "版本内容快照"
        varchar changelog
        boolean is_current
        varchar published_by "发布人用户名"
        datetime published_at
        datetime created_at
        datetime updated_at
    }
```

### 4.3 表结构说明

**prompts**

| 字段 | 类型 | 约束 | 默认 | 说明 |
|---|---|---|---|---|
| `id` | BIGINT | PK | – | 主键 |
| `name` | VARCHAR(200) | NOT NULL | – | Prompt 名称 |
| `description` | VARCHAR(500) | NULL | – | 描述 |
| `category` | VARCHAR(50) | NOT NULL | `general` | 分类（对话/分析/写作等） |
| `tags` | JSON | NULL | – | 标签数组 |
| `content` | TEXT | NOT NULL | – | Prompt 正文 |
| `variables` | JSON | NULL | – | 变量定义数组（name/description/default 等） |
| `version` | VARCHAR(50) | NOT NULL | `v0.1` | 当前版本号 |
| `status` | VARCHAR(20) | NOT NULL | `draft` | `draft` / `published` |
| `created_by` | BIGINT | NULL, FK → users.id (SET NULL), INDEX | NULL | **V2 改造**：原 VARCHAR(100) 用户名 → 用户 id |
| `created_at` / `updated_at` | DATETIME | NOT NULL | – | 时间戳 |

**prompt_versions**

| 字段 | 类型 | 约束 | 默认 | 说明 |
|---|---|---|---|---|
| `id` | BIGINT | PK | – | 主键 |
| `prompt_id` | BIGINT | NOT NULL, FK → prompts.id (CASCADE), INDEX | – | 所属 Prompt |
| `version` | VARCHAR(50) | NOT NULL | – | 版本号 |
| `content` | TEXT | NOT NULL | – | 该版本内容快照 |
| `changelog` | VARCHAR(500) | NULL | – | 变更说明 |
| `is_current` | BOOLEAN | NOT NULL | false | 是否当前版本 |
| `published_by` | VARCHAR(100) | NULL | – | 发布人用户名（展示用） |
| `published_at` | DATETIME | NULL | – | 发布时间 |
| `created_at` / `updated_at` | DATETIME | NOT NULL | – | 时间戳 |

### 4.4 V2 迁移

1. `prompts.created_by`：`VARCHAR(100) NULL` → `BIGINT NULL`，加 FK → `users.id` `ON DELETE SET NULL`、INDEX；按 username 回填，找不到置 NULL。
2. Read schema 新增 `created_by_name`（JOIN users，展示用）。
3. 审计：`DELETE /prompts/{id}` 写 `audit_logs`（`module=prompt`）。
4. 权限拦截：按 §2.2 挂权限码 + 归属校验。

---

## 5. 实施任务（无代码）

- [ ] **Task 1 — 权限码拦截**：`/prompts` 路由按 §2.2 挂 `require_permission`。
- [ ] **Task 2 — 归属校验**：Service 写操作（update/delete/publish/rollback）加 owner 判定 → `40302`；读路径不加。
- [ ] **Task 3 — created_by 迁移与展示**：按 §4.4 迁移 + `created_by_name`。
- [ ] **Task 4 — 审计**：删除 Prompt 写 `audit_logs`。
- [ ] **Task 5 — 前端权限显隐与回滚入参**：菜单/按钮/路由守卫按权限码 + owner 显隐；`rollbackPrompt` 改发 `version_id`。
- [ ] **Task 6 — 回归验收**：按 §6。

---

## 6. 验收标准

- [ ] 匿名访问 `/prompts` → 401；`viewer` 读成功、写 40301。
- [ ] `operator` 对他人 Prompt 的 update/publish/rollback/delete → 40302；对自己的成功；公共资源持权限码即可；超管任意成功。
- [ ] 有 `prompt:edit` 无 `prompt:publish` 调用 publish/rollback → 40301。
- [ ] 发布生成新版本且 `is_current` 唯一；回滚到不存在版本 → 42002；回滚后 `prompts.version/content` 与目标版本一致。
- [ ] 删除 Prompt 级联删除版本；`audit_logs` 可查到 `delete/prompt`。
- [ ] 存量 Prompt 的 `created_by` 已回填为 admin user_id，`created_by_name` 正确。
- [ ] 前端：`viewer` 无创建/编辑/删除/发布按钮；非 owner 的写操作按钮置灰。
