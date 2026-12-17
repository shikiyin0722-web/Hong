# 授权（RBAC）模块计划书（rbac-plan.md）

> **基线**：`docs/prd/PROJECT_SPEC_V2.md` §5（授权，RBAC 权限判断）、§7（数据模型变更）、§8（授权/审计验收）。
> **文档定位**：只写设计文档（架构设计 / UI 设计 / 数据库设计），**不编写代码**。
> **关联**：认证见 [auth-plan.md](auth-plan.md)；用户/角色/权限管理页面见 [system-plan.md](system-plan.md)；各业务模块的权限码映射见对应 `*-plan.md`。

**Goal:** 建立「权限码 + 对象归属」两层授权模型：权限码体系、内置角色、服务端拦截、前端 `AuthContext` 权限落地、审计日志，以及配套数据模型迁移。

**Architecture:** 前后端分离。后端在 `src/core/deps.py` 新增 `require_permission(code)` 依赖工厂，在 API 层拦截权限码、在 Service 层做对象归属检查，实时查库（不信任 JWT 内容）；前端新建 `AuthContext` 持有 `GET /api/v1/users/me` 返回的 `permission_codes[]`，驱动菜单与按钮显隐。

**Tech Stack:** FastAPI `Depends` / SQLAlchemy 2.0 async / Pydantic v2 / Alembic；React 19 Context API / React Router v7 / Shadcn UI。

**Spec:** `docs/prd/PROJECT_SPEC_V2.md`（§5、§7、§8）

## 全局约束（Global Constraints）

- 前后端分离，非单体；前端仅 PC Web（无移动端/小程序）；后端 Python + FastAPI + SQLAlchemy + Pydantic。
- 统一响应 `ResponseSchema{code,message,data}`，业务错误 HTTP 200 + 业务码；分页 `PageResult`。
- 权限码格式 `<module>:<action>`，**精确字符串匹配，不支持通配符**；拥有某模块任一权限码即隐式拥有该模块 `list`。
- **方案 A（读放开、写收紧）**：归属只约束写操作；读（列表/详情/版本）不做归属检查。
- 权限实时生效：每次请求实时查库（用户 → 角色 → 权限），JWT 中 `role_codes` 仅用于前端展示/菜单渲染。
- 超管（`users.is_superuser=true`）跳过两层检查；前端拿到的 `permission_codes` 超管为 `["*"]`。
- 本计划书只产出文档，不写代码。

## 审查重点（Review Focus）

- 读放开边界：viewer 的列表/详情必须**全平台可见**（含他人创建资源），不得做数据范围裁剪；写（edit/delete/publish/test）非 owner → `40302`。
- 公共资源（`created_by IS NULL`，含存量回填失败与删除用户后 SET NULL）：持写权限码即可操作，不触发 40302。
- 匿名调用 `POST /users`、`PUT /roles/{id}/permissions` 等系统管理写接口必须 401（现状零认证，V2 强制补上）。
- 「拥有模块任一权限码 → 隐式拥有 `list`」与精确匹配的边界：只持 `agent:create` 的用户也能列出 Agent；未持任何 `agent:*` 码则访问列表 → `40301`。
- 角色改权限后**无需重登**，下一次请求即生效；内置角色（`is_system=true`）不可删除；遗留种子码（`agent:*` 等）保留但不再作为拦截依据。
- 存量 `created_by` 为 VARCHAR(用户名)：按 username 回填 BIGINT；找不到对应用户 → NULL（公共资源）；`created_by_name` 仅做展示，不参与判断。

---

## 1. 模块概述

| 项 | 内容 |
|---|---|
| 负责 | 权限码体系、两层授权模型（权限码 + 对象归属）、内置角色、`require_permission` 拦截、`/users/me` 权限集、前端 `AuthContext` 与菜单/按钮权限、审计日志、V2 数据迁移 |
| 不负责 | 登录认证（→ auth-plan）、各业务模块的 CRUD（→ 对应模块计划书）、资源显式共享（二期）、团队/项目级隔离（本期不做） |
| PRD 条款 | §5.1 ~ §5.6、§7、§8 |

### 1.1 两层授权模型

```
请求 → 第1层【权限码】该用户（经角色聚合）是否拥有 <module>:<action> 权限码？
         否 → 拒绝 40301（无权限码）
         是 → 第2层【对象归属】（只约束写操作）
            写（edit/delete/publish/test 等作用于资源实例的操作）：
               owner=创建者（resource.created_by == user.id）或超管 → 放行；否则 40302
            读（list/详情/版本/文档）：不检查归属，第1层通过即放行
```

- **超级管理员**（`users.is_superuser=true`）跳过全部两层检查（但仍受系统管理接口本身的 `system:*` 权限码约束）。
- 权限码是**操作能力**的判定，对象归属是**数据范围**的判定；写操作两关都过才放行，读操作只过第 1 层。

---

## 2. 架构设计

### 2.1 后端架构（授权核心）

```
src/
├── core/deps.py                  # 既有 get_current_user；V2 新增 require_permission(code: str) 依赖工厂
├── core/permissions.py           # （建议）权限聚合辅助：取用户权限码并集、隐式 list 兜底、超管判定
└── modules/
    ├── user/  role/  permission/ # 权限码/角色/用户的存储与系统管理接口（V2 补认证拦截）
    ├── audit/                    # （V2 新增）audit_logs 模型 + GET /api/v1/audit-logs
    └── agent/model/prompt/knowledge/tool/   # 业务路由挂 require_permission + Service 层归属校验
```

**权限判定流程（`require_permission(code: str)`）**

1. 依赖 `get_current_user` 得到当前用户（未登录/失效 → 401）。
2. **超管口径**（与 PRD §5.3 绕过行一致）：
   - 若 `code` 为系统管理权限码（`system:*`）：**不做超管短路**，按第 3–5 步实时查库判定（超管仍受 `system:*` 约束；种子 `super_admin` 角色已含全部 `system:*`，不影响日常使用）；
   - 其他业务权限码：`user.is_superuser` 为真 → 直接放行（不查库）。
3. 实时查库：`user → user_roles → roles → role_permissions → permissions`，取 `permissions.code` 并集 `codes`（单次 JOIN 查询，单请求 ≤ 2 次查询）。
4. **隐式 list 兜底**：把 `codes` 中任一包含模块前缀的权限码补齐为 `{module}:list` 加入判定集合。
5. `code in 判定集合` 则放行，否则抛 `BizException(code=40301, message="无权限")`。
6. 权限码判定为**精确字符串匹配**，不支持通配符（超管由 `is_superuser` 直接短路，`*` 仅用于前端 `permission_codes` 展示）。

**对象归属校验（Service 层）**

- 判定：`resource.created_by == user.id or user.is_superuser`；`created_by IS NULL` 视为公共资源，直接通过。
- 仅对**写操作**（edit/delete/publish/test 等资源实例操作）调用；失败抛 `BizException(code=40302, message="无权限操作该资源")`。
- 读操作（list/detail/versions/文档/分段查看）**不调用**归属判定。
- API 层不重复判断归属；权限码拦截统一在 API 层由 `Depends(require_permission(...))` 完成。

**系统管理接口补认证（V2 强制项，现状匿名可写）**

| 模块 | 读接口（只要求已登录） | 写接口（登录 + 权限码） |
|---|---|---|
| users | `GET /users/search`、`GET /users/{id}`、`GET /users`、`GET /users/{id}/roles` | `POST /users`、`PUT /users/{id}/roles`、`DELETE /users/{id}` → `system:user:manage` |
| roles | `GET /roles/search`、`GET /roles/`、`GET /roles/{id}` | `POST /roles`、`PUT /roles/{id}`、`DELETE /roles/{id}`、`PUT /roles/{id}/permissions` → `system:role:manage` |
| permissions | `GET /permissions/search`、`GET /permissions/`、`GET /permissions/{id}` | `POST /permissions`、`PUT /permissions/{id}`、`DELETE /permissions/{id}` → `system:permission:manage` |
| audit | – | `GET /audit-logs` → `system:audit:view`（新接口，读也需权限码） |

> `GET /api/v1/users/me` 只要求已登录（不挂 `system:*`）。

### 2.2 权限码体系（V2 全量 seed）

| 模块 | 权限码 |
|---|---|
| agent | `agent:list` `agent:create` `agent:edit` `agent:delete` `agent:test` `agent:publish` |
| model | `model:list` `model:create` `model:edit` `model:delete` |
| prompt | `prompt:list` `prompt:create` `prompt:edit` `prompt:delete` `prompt:publish` |
| knowledge | `knowledge:list` `knowledge:create` `knowledge:edit` `knowledge:delete` `knowledge:test` |
| tool | `tool:list` `tool:create` `tool:edit` `tool:delete` `tool:test` |
| conversation | `conversation:list` `conversation:export` |
| analytics | `analytics:view` |
| system | `system:user:manage` `system:role:manage` `system:permission:manage` `system:audit:view` |
| assistant | `assistant:use` |

- `permissions` 新增可空字段 `module VARCHAR(50)`（用于权限管理页模块筛选/分组，不改变 `code` 存储方式）。
- 读取类兜底：拥有某模块任一权限码即隐式拥有该模块 `list` 读权限；`analytics:view` 缺失时数据分析页不可见。
- **遗留种子码**（如 `agent:*`、`user:list` 等旧宽粒度码）：保留在库中不删除（幂等共存），不再作为拦截依据；前端权限页展示并标注「遗留码」。

### 2.3 内置角色与权限分配

| 角色 code | 名称 | 权限 | is_system |
|---|---|---|---|
| `super_admin` | 超级管理员 | 全部权限码 + 种子管理员用户 `is_superuser=true`（双重保险） | `true` |
| `admin` | 管理员 | 全部权限码（含 `system:*` 与 `assistant:use`） | `true` |
| `operator` | 运营 | 各业务模块 `list/create/edit/test` + `conversation:list` + `analytics:view` + `assistant:use`（不含 delete/publish/system） | `true` |
| `viewer` | 只读用户 | 各模块 `list` + `conversation:list` + `analytics:view`（不含 `assistant:use`） | `true` |

- 内置角色删除保护：`RoleService.delete_role` 增加守卫，`is_system=true` 时抛业务错误（规划码 `35002`，见 §2.5；现状 `RoleService` 以无 code 的 `BizException` 抛错，V2 一并规范为数字码），前端角色页对应按钮置灰。
- 一个用户可挂多个角色，有效权限 = 各角色权限的**并集**。
- 角色改权限**实时生效**：服务端每次请求实时查库；JWT 中的 `role_codes` 仅用于前端展示/菜单渲染。

### 2.4 `/users/me` 响应扩展

```json
{
  "code": 200, "message": "success",
  "data": {
    "user": { "id": 1, "username": "admin", "email": "admin@x.com", "is_active": true },
    "roles": [ { "id": 1, "code": "super_admin", "name": "超级管理员" } ],
    "permission_codes": ["*"]
  }
}
```

- `permission_codes` 为角色权限并集；超管返回 `["*"]`；无角色返回 `[]`。
- 对应后端：`GET /api/v1/users/me` 的 `UserRead` → `UserMeRead{user, roles[], permission_codes[]}`（`UserRead` 原有字段保持不变以兼容）。

### 2.5 错误码（V2 新增）

| 业务码 | message | 触发层 |
|---|---|---|
| `40301` | 无权限 | API 层 `require_permission`：缺少权限码 |
| `40302` | 无权限操作该资源 | Service 层：写操作非 owner 且非超管 |
| `35001`（规划） | 角色不存在 | 角色模块 `RoleService`（现状以无 code 的 `BizException` 抛错，V2 规范为数字码） |
| `35002`（规划） | 内置角色不可删除 | `RoleService.delete_role`：`is_system=true` |

> 沿用现状约定：HTTP 一律 200，业务码在 body；账号禁用仍走认证层 `401`（不设新码）。

### 2.6 业务模块权限码映射（速查）

| 模块 | 读接口权限码 | 写接口权限码（另做 owner 校验） |
|---|---|---|
| agent | `agent:list` | create→`agent:create`；edit→`agent:edit`；delete→`agent:delete`；publish/rollback→`agent:publish`；test→`agent:test` |
| model（含 provider） | `model:list` | create→`model:create`；edit→`model:edit`；delete→`model:delete` |
| prompt | `prompt:list` | create→`prompt:create`；edit→`prompt:edit`；delete→`prompt:delete`；publish/rollback→`prompt:publish` |
| knowledge | `knowledge:list` | create→`knowledge:create`；edit→`knowledge:edit`；delete→`knowledge:delete`；retrieval-test→`knowledge:test` |
| tool | `tool:list` | create→`tool:create`；edit/enable/disable→`tool:edit`；delete→`tool:delete`；test→`tool:test` |
| conversation | `conversation:list`；export→`conversation:export` | – |
| analytics | `analytics:view` | – |
| system | 读接口仅登录 | `system:user:manage` / `system:role:manage` / `system:permission:manage` / `system:audit:view` |
| assistant | – | `assistant:use`（仅前端入口显隐） |

### 2.7 前端权限落地（AuthContext）

- 新建 `app/src/contexts/AuthContext.tsx`（不引入状态管理库）：
  - state：`user`、`roles[]`、`permissionCodes[]`、`loading`、`error`；
  - 登录成功（或 `AuthGuard` 挂载时已有 token）后调用 `GET /api/v1/users/me`，把 `roles[] / permission_codes[]` 存入 Context；
  - 提供 `hasPermission(code: string): boolean`：`permission_codes` 含 `"*"` 或含 `code` 返回 true；Mock 模式恒为 true；
  - 提供 `refresh()` 供权限变更后手动刷新。
- **`apiClient` 改造**：识别业务 `code=401`（HTTP 200 + body）→ 清 token → 跳转 `/login`（现状 `client.ts` 仅处理 HTTP 状态码 401，见 auth-plan §2.3）。
- `DashboardLayout` 侧边栏菜单按权限码过滤：

| 菜单 | 权限码 |
|---|---|
| 工作台 | 登录即可（不过滤） |
| Agent管理 | `agent:list` |
| 模型管理 | `model:list` |
| Prompt管理 | `prompt:list` |
| 知识库 | `knowledge:list` |
| 工具管理 | `tool:list` |
| 对话日志 | `conversation:list` |
| 数据统计 | `analytics:view` |
| 系统管理（组） | 任一 `system:*`（`system:user:manage` / `system:role:manage` / `system:permission:manage` / `system:audit:view`）；组内子项按各自权限码 |
| 右下角助手气泡 | `assistant:use` |

- 各模块页面的 创建/编辑/删除/发布/测试 按钮按「权限码 + 对象归属（owner 或超管）」显隐。
- 无权限进入路由后展示 403 提示页（见 §3.5）。
- `*`（超管通配）= 全放行；Mock 模式下权限全放行，开发体验不变。

### 2.8 审计（PRD §5.6）

- 表 `audit_logs`（字段见 §4.3）；`action` 固定词汇 `login_success / login_fail / create / update / delete`；`module` 取 `auth / user / role / permission / agent / model / prompt / knowledge / tool / conversation`。
- 记录范围：登录成功/失败（auth-plan）、系统管理模块（用户/角色/权限）全部写操作、业务资源 `delete`。不记录 list/读。
- 新增后端接口 `GET /api/v1/audit-logs`：挂 `Depends(get_current_user)` + `require_permission("system:audit:view")`；分页，query 参数 `username`、`module`、`start`、`end`（均可选）；响应 `PageResult<AuditLogRead>`。
- 前端 `/system/audit` 页从 Mock 切换到真实接口（调 `apiClient` + 分页筛选）。

---

## 3. UI 设计（页面设计）

### 3.1 静态原型与设计规范

- 权限相关的管理界面位于 `docs/ui/v9_system.html`（系统管理：用户管理 / 角色权限 / 权限管理 / 审计日志等）。
- 设计规范：`docs/design/ui/ChenguangAgentDesign.md`（主色 `#2C3E50`、强调 `#EFA47F`、辅助 `#1ABC9C`、卡片圆角 4px、表格行交替背景 `#F9F9F9`）。
- 菜单/按钮权限过滤后的静态表现：对照 `docs/ui/v1~v9` 原型，无权限时菜单项直接不渲染（不是置灰）。

### 3.2 授权相关 UI 行为清单

| 场景 | 无权限时表现 | 权限码 |
|---|---|---|
| 侧边栏业务菜单 | 菜单项不渲染 | 各模块 `xxx:list` |
| 系统管理组 | 组不渲染 | 任一 `system:*` |
| 助手气泡 | 不渲染 | `assistant:use` |
| 列表页「创建 xxx」按钮 | 隐藏 | `xxx:create` |
| 行内「编辑/删除/发布/测试/启停」 | 无权限码隐藏；有权限码但非 owner 时置灰或隐藏（owner 或超管可见） | `xxx:edit/delete/publish/test` |
| 直接访问无权限路由 | 显示 403 提示页 | – |

### 3.3 角色权限矩阵（`/system/roles`，v9_system.html）

```
┌──────────────────────────────────────────────────────────┐
│ 角色权限                                   [+ 创建角色]   │
├──────────────────────────────────────────────────────────┤
│ 角色名称   描述             用户数  内置   操作            │
│ 超级管理员 全部权限          2     [内置]  编辑 / 查看      │
│ 管理员    全部权限(含系统)   2     [内置]  编辑 / 查看      │
│ 运营      业务读写           3     [内置]  编辑 / 查看      │
│ 只读用户  仅查看             2     [内置]  编辑 / 查看      │
│ 开发者    自定义             5     –       编辑 / 删除 / 查看│
├──────────────────────────────────────────────────────────┤
│ 权限矩阵（选中：运营）        按模块分组（module 字段筛选）  │
│ 模块          list create edit delete publish test 其他     │
│ Agent管理      ✓    ✓     ✓     –     –      ✓     –       │
│ 模型管理       ✓    ✓     ✓     –     –      –     –       │
│ Prompt管理     ✓    ✓     ✓     –     –      –     –       │
│ 知识库管理     ✓    ✓     ✓     –     –      ✓     –       │
│ 工具管理       ✓    ✓     ✓     –     –      ✓     –       │
│ 对话日志       ✓    –     –     –     –      –    export   │
│ 数据统计       ✓(analytics:view)                            │
│ 系统管理       –（不可见）                                  │
│ 智能助手       ✓(assistant:use)                             │
│                                        [取消]  [保存权限]   │
└──────────────────────────────────────────────────────────┘
```

- 角色行：内置角色显示「内置」徽标，删除按钮置灰不可点。
- 权限分配：按 `module` 分组勾选 `permissions.code`；「遗留码」展示灰色 Badge「遗留」。

### 3.4 权限管理页（`/system/permissions`）

- 列表：ID / 模块标签（`module` 字段颜色区分）/ 权限编码 / 名称 / 描述 / 操作。
- 筛选：关键词搜索 + 模块筛选（`module`）；遗留码标注「遗留码」。
- CRUD：创建（code 采用 `module:action` 规范）、编辑（name/description/module）、删除（二次确认）。

### 3.5 403 提示页（新增，全局）

```
┌──────────────────────────────────────────────┐
│                                              │
│                  🔒 403                      │
│            您没有权限访问该页面                │
│         （当前账号缺少所需权限码）             │
│              [ 返回工作台 ]                   │
│                                              │
└──────────────────────────────────────────────┘
```

- 路由守卫（`AuthGuard` 内）检测当前路由所需权限码不在 `permission_codes` → 渲染 403 页；不跳转、不白屏。

### 3.6 审计日志页（`/system/audit`，V2 接真实接口）

- 顶部统计/筛选：`username`（用户）、`module`（模块下拉：auth/user/role/permission/agent/model/prompt/knowledge/tool/conversation）、`start` ~ `end`（时间范围）。
- 表格列：时间 / 用户 / 操作（action） / 模块（module） / 详情（detail） / IP。
- 分页（沿用 `Pagination` 组件）；改造点：`services/api/system.ts` 增加 `getAuditLogs(params)` 指向 `GET /audit-logs`，页面从 Mock 切到真实接口（`system:audit:view` 才可见菜单）。

---

## 4. 数据库设计

### 4.1 概念模型（类图）

```mermaid
classDiagram
    class User {
        +bigint id
        +string username
        +boolean is_superuser
    }
    class Role {
        +bigint id
        +string code
        +string name
        +boolean is_system
    }
    class Permission {
        +bigint id
        +string code
        +string name
        +string module
    }
    class AuditLog {
        +bigint id
        +bigint user_id
        +string username
        +string action
        +string module
        +bigint target_id
        +string detail
        +string ip_address
        +datetime created_at
    }
    class Agent {
        +bigint id
        +bigint created_by
    }
    class LLMModel {
        +bigint id
        +bigint created_by
    }
    class Prompt {
        +bigint id
        +bigint created_by
    }
    class KnowledgeBase {
        +bigint id
        +bigint created_by
    }
    class Tool {
        +bigint id
        +bigint created_by
    }

    User "1" -- "*" Role : user_roles (M:N)
    Role "1" -- "*" Permission : role_permissions (M:N)
    User "1" -- "*" AuditLog : user_id (可空)
    User "0..1" -- "*" Agent : created_by (owner)
    User "0..1" -- "*" LLMModel : created_by (owner)
    User "0..1" -- "*" Prompt : created_by (owner)
    User "0..1" -- "*" KnowledgeBase : created_by (owner)
    User "0..1" -- "*" Tool : created_by (owner)
```

### 4.2 物理模型（ER 模型）

```mermaid
erDiagram
    users ||--o{ user_roles : ""
    roles ||--o{ user_roles : ""
    roles ||--o{ role_permissions : ""
    permissions ||--o{ role_permissions : ""
    users |o--o{ audit_logs : ""
    users |o--o{ agents : "created_by, SET NULL"
    users |o--o{ models : "created_by, SET NULL"
    users |o--o{ prompts : "created_by, SET NULL"
    users |o--o{ knowledge_bases : "created_by, SET NULL"
    users |o--o{ tools : "created_by, SET NULL"

    users {
        bigint id PK
        varchar username UK
        varchar email UK
        varchar hashed_password
        boolean is_active
        boolean is_superuser
        datetime last_login
        datetime created_at
        datetime updated_at
    }
    roles {
        bigint id PK
        varchar code UK
        varchar name
        varchar description
        boolean is_system "V2 新增"
        datetime created_at
        datetime updated_at
    }
    permissions {
        bigint id PK
        varchar code UK
        varchar name
        varchar description
        varchar module "V2 新增"
        datetime created_at
        datetime updated_at
    }
    user_roles {
        bigint user_id PK,FK
        bigint role_id PK,FK
    }
    role_permissions {
        bigint role_id PK,FK
        bigint permission_id PK,FK
    }
    audit_logs {
        bigint id PK
        bigint user_id FK "可空"
        varchar username
        varchar action
        varchar module
        bigint target_id
        text detail
        varchar ip_address
        datetime created_at
    }
    agents {
        bigint id PK
        bigint created_by FK "V2: VARCHAR→BIGINT，可空，SET NULL"
    }
    models {
        bigint id PK
        bigint created_by FK "V2: 新增，可空，SET NULL"
    }
    prompts {
        bigint id PK
        bigint created_by FK "V2: VARCHAR→BIGINT，可空，SET NULL"
    }
    knowledge_bases {
        bigint id PK
        bigint created_by FK "V2: VARCHAR→BIGINT，可空，SET NULL"
    }
    tools {
        bigint id PK
        bigint created_by FK "V2: VARCHAR→BIGINT，可空，SET NULL"
    }
```

### 4.3 表结构说明（V2 变更部分）

**roles（新增字段）**

| 字段 | 类型 | 约束 | 默认 | 说明 |
|---|---|---|---|---|
| `is_system` | BOOLEAN | NOT NULL | `false` | 内置角色标记（`super_admin/admin/operator/viewer` 为 `true`），不可删除、可改权限 |

**permissions（新增字段）**

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| `module` | VARCHAR(50) | NULL, INDEX | 所属模块（agent/model/prompt/knowledge/tool/conversation/analytics/system/assistant），用于权限页筛选/分组 |

**audit_logs（新表）**

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| `id` | BIGINT | PK, AUTO_INCREMENT | 主键 |
| `user_id` | BIGINT | NULL, FK → users.id (SET NULL) | 操作者；登录失败时为空 |
| `username` | VARCHAR(100) | NULL, INDEX | 冗余用户名 |
| `action` | VARCHAR(50) | NOT NULL, INDEX | `login_success/login_fail/create/update/delete` |
| `module` | VARCHAR(50) | NOT NULL, INDEX | `auth/user/role/permission/agent/model/prompt/knowledge/tool/conversation` |
| `target_id` | BIGINT | NULL | 目标资源 ID |
| `detail` | TEXT | NULL | 详情 JSON 文本 |
| `ip_address` | VARCHAR(64) | NULL | 来源 IP |
| `created_at` | DATETIME | NOT NULL, INDEX | 记录时间 |

**资源表 `created_by`（5 张）**

| 表 | V2 前 | V2 后 |
|---|---|---|
| `agents` | `created_by VARCHAR(100) NULL`（用户名） | `created_by BIGINT NULL`，FK → users.id，ON DELETE SET NULL，INDEX |
| `prompts` | 同上 | 同上 |
| `knowledge_bases` | 同上 | 同上 |
| `tools` | 同上 | 同上 |
| `models` | 无 | **新增** `created_by BIGINT NULL`，FK → users.id，ON DELETE SET NULL，INDEX |

- `model_providers`：**不加** `created_by`，保持公共资源，仅受 `model:*` 权限码约束。
- Read schema：`created_by` 语义变为 BIGINT（用户 id），新增可选字段 `created_by_name`（service 层 JOIN users 取 username，查不到 NULL）供前端展示；权限判断一律用 id 字段。

### 4.4 V2 迁移与回填（PRD §7）

1. **迁移脚本**：`alembic revision --autogenerate -m "V2: RBAC 授权字段与审计表"` → `alembic upgrade head`。
2. **created_by 改造（agents/prompts/knowledge_bases/tools）**：
   - 先把旧 `VARCHAR` 值回填：以旧值（用户名）匹配 `users.username`，取对应 `users.id` 写入 `created_by`；
   - 查不到对应用户的旧值 → 置 `NULL`（公共资源）；
   - 种子数据默认以 `admin` 用户名创建 → 回填后归属 `admin` 的 user_id；
   - 同一列原地改造（VARCHAR → BIGINT），不另建列；迁移包含外键 `ON DELETE SET NULL`。
3. **models**：新增 `created_by BIGINT NULL`，存量 `NULL`（公共资源）。
4. **roles.is_system** / **permissions.module**：新增字段。
5. **audit_logs**：新表。
6. **seed（独立迁移或 `init_data.py`，幂等可重跑）**：
   - 全量权限码（§2.2 + `module` 字段）；
   - 4 个内置角色（`is_system=true`）及权限分配（§2.3）；
   - 种子管理员 `is_superuser=true`、角色 `super_admin`；
   - **遗留种子码保留不删除**（`agent:*`、`user:list` 等），`module` 置 NULL，前端标注「遗留码」。

---

## 5. 实施任务（无代码）

- [ ] **Task 1 — 数据模型迁移**：按 §4.4 建迁移（created_by 改造/新增、roles.is_system、permissions.module、audit_logs、created_by_name 展示字段由 service 层提供）。
- [ ] **Task 2 — 种子数据**：`init_data.py` 幂等写入权限码 + 4 内置角色 + `is_system=true` + 管理员绑定 `super_admin`。
- [ ] **Task 3 — `require_permission` 依赖工厂**：`src/core/deps.py` 实现依赖工厂与权限并集/隐式 list 兜底/超管短路；抛 `40301`。
- [ ] **Task 4 — 系统管理接口补认证**：users/roles/permissions 路由挂 `get_current_user`（读）与 `require_permission("system:*")`（写）；`GET /audit-logs` 挂 `system:audit:view`。
- [ ] **Task 5 — 业务模块权限码拦截 + 归属校验**：按 §2.6 映射挂权限码；在 Service 层写操作加 owner 校验（`40302`），读路径不加。
- [ ] **Task 6 — `/users/me` 扩展 + 内置角色删除守卫**：返回 `{user, roles[], permission_codes[]}`（超管 `["*"]`）；`RoleService.delete_role` 对 `is_system` 抛错；`RoleRead`/`PermissionRead` 补充 `is_system`/`module`。
- [ ] **Task 7 — 审计写入与查询**：登录、系统管理写操作、业务 delete 写 `audit_logs`；实现 `GET /audit-logs` 分页筛选。
- [ ] **Task 8 — 前端权限落地**：`AuthContext`；菜单/按钮过滤；403 页；`/system/audit` 接真实接口；Mock 全放行。
- [ ] **Task 9 — 回归验证**：跑 PRD §8 授权/审计验收用例（viewer/operator/超管/公共资源/种子资源/删除用户/匿名 401/角色改权限即时生效）。

---

## 6. 验收标准（对应 PRD §8 授权 + 审计）

- [ ] `viewer` 用户：所有写接口 `40301`；列表可见全部资源（只读，含他人创建的），对任意资源详情可读、写操作 `40301`。
- [ ] `operator` 用户：对他人创建的 Agent 执行 edit → `40302`；对自己的 Agent edit → 成功。
- [ ] 超管：任意资源可操作。
- [ ] 公共资源（`created_by IS NULL`）：有权限码即可操作，不触发 `40302`。
- [ ] 存量种子资源（回填后归属 admin）：viewer 列表可见（只读）；admin/超管可操作。
- [ ] 删除某用户后：其名下资源 `created_by` 变 NULL（公共资源），用户删除不被资源阻塞。
- [ ] 匿名（未带 token）调用 `POST /users`、`PUT /roles/{id}/permissions` → `401`（V2 补拦截验证）。
- [ ] 角色改权限后，该角色用户下一次请求即按新权限判定（无需重登）。
- [ ] 前端：`viewer` 登录后侧边栏不显示「创建 Agent」入口与删除按钮；系统管理菜单仅 `super_admin/admin`（或持有 `system:*` 者）可见；助手气泡仅 `assistant:use` 持有者可见。
- [ ] 审计：登录成功/失败、用户删除、Agent 删除可查。
- [ ] 内置角色（`is_system=true`）删除被拒（`35002`）；遗留码保留可展示且不再参与拦截。
- [ ] 前端：业务 `code=401`（HTTP 200）时 `apiClient` 清 token 并跳 `/login`（针对失效/禁用用户的下一次请求）。
