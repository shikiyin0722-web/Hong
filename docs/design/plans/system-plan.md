# 系统管理模块计划书（system-plan.md）

> **基线**：`docs/prd/PROJECT_SPEC_V2.md` §5.4（内置角色）、§5.5（系统管理接口补认证）、§5.6（审计）、§7（数据模型变更）；`docs/PROJECT_SPEC.md` §3.2、§4.3（路由）、§5.1。
> **文档定位**：只写设计文档（架构设计 / UI 设计 / 数据库设计），**不编写代码**。
> **关联**：授权机制（`require_permission` / 归属 / AuthContext）见 [rbac-plan.md](rbac-plan.md)；认证见 [auth-plan.md](auth-plan.md)。

**Goal:** 系统管理模块：用户 / 角色 / 权限的 CRUD 与角色分配、审计日志查询；V2 补齐系统管理接口的登录与权限码拦截，`roles.is_system` / `permissions.module` 字段落地，`/system/audit` 页对接真实审计接口。

**Architecture:** 前后端分离。后端 `src/modules/user`、`role`、`permission`（五件套分层）+ `src/modules/audit`（V2 新增审计日志查询）；前端 `app/src/pages/system/*` 页面 + `app/src/services/{api,mock}/system.ts` 服务层。写接口挂 `require_permission("system:*")`，读接口仅要求已登录。

**Tech Stack:** React 19 / TypeScript / Vite 7 / React Router v7 / Shadcn UI (Radix) / Tailwind CSS v4 / lucide-react；FastAPI / SQLAlchemy 2.0 async / Pydantic v2 / Alembic。

**Spec:** `docs/prd/PROJECT_SPEC_V2.md`

## 全局约束（Global Constraints）

- 前后端分离，非单体；前端仅 PC Web（无移动端/小程序）；统一 `/api/v1` 前缀；统一响应 `ResponseSchema`、分页 `PageResult`、业务异常 `BizException`（HTTP 200 + 业务码）。
- V2 权限码：`system:user:manage`、`system:role:manage`、`system:permission:manage`、`system:audit:view`。
- 系统管理**读接口只要求已登录**（`get_current_user`）；**写接口**需登录 + 对应 `system:*` 权限码；`GET /audit-logs` 需 `system:audit:view`。
- 审计：系统管理模块全部写操作写 `audit_logs`（`create/update/delete`）。
- 本计划书只产出文档，不写代码。

## 审查重点（Review Focus）

- 现状 `users/roles/permissions` 路由零认证匿名可写：V2 后匿名调用任何写接口必须 401；登录但无 `system:*` 权限码必须 `40301`。
- 内置角色（`roles.is_system=true`）删除被拒绝并前端置灰；`super_admin/admin/operator/viewer` 初始为 `is_system=true`。
- 用户被删除后其名下业务资源 `created_by` 置 NULL（`ON DELETE SET NULL`），删除不被资源阻塞；`user_roles` 级联清理。
- 创建用户 `password` 长度 ≥ 8（V2）；`is_active=false` 用户下一次请求 401。
- 权限管理页 `permissions.module` 为空的是「遗留码」（`agent:*`、`user:list` 等）：展示但标注，不入拦截依据。
- 权限分配（`PUT /roles/{id}/permissions`）后实时生效：角色权限变更后的下一次请求即按新权限判定。

---

## 1. 模块概述

| 项 | 内容 |
|---|---|
| 负责 | 用户 CRUD + 分配角色、角色 CRUD + 分配权限、权限 CRUD、审计日志查询、用户/角色/权限页面 |
| 存量 Mock 页面（本期不改造） | API 密钥 `/system/api-keys`、告警规则 `/system/alerts`、系统配置 `/system/settings`（前端仍为 Mock 数据，后端暂无表/接口） |
| PRD 条款 | §5.4、§5.5、§5.6、§7、§8（授权/审计验收中系统管理相关项） |

---

## 2. 架构设计

### 2.1 后端架构

```
src/modules/
├── user/{api,service,repository,model,schema}.py        # 既有模块
├── role/{api,service,repository,model,schema}.py        # 既有模块
├── permission/{api,service,repository,model,schema}.py  # 既有模块
└── audit/{api,service,repository,model,schema}.py       # V2 新增：audit_logs 查询
```

- 依赖注入链：`api ← Depends(get_xxx_service) ← service ← repository ← BaseRepository`。
- 路由：所有路由挂在 `/api/v1` 前缀；用户 `/users`、角色 `/roles`、权限 `/permissions`、审计 `/audit-logs`。

### 2.2 接口清单（V2 拦截标注）

**用户 `/api/v1/users`**

| 方法 | 路径 | 说明 | V2 鉴权 |
|---|---|---|---|
| POST | `/users` | 创建用户（username, email, password ≥ 8） | 登录 + `system:user:manage` |
| GET | `/users/search` | 分页搜索用户（page, page_size, keyword） | 登录 |
| GET | `/users/me` | 当前登录用户（V2 扩展 `{user, roles[], permission_codes[]}`） | 登录 |
| GET | `/users/{user_id}` | 用户详情（含 roles） | 登录 |
| GET | `/users` | 用户全量列表 | 登录 |
| GET | `/users/{user_id}/roles` | 用户的角色列表 | 登录 |
| PUT | `/users/{user_id}/roles` | 给用户分配角色（`role_ids`） | 登录 + `system:user:manage` |
| DELETE | `/users/{user_id}` | 删除用户（`user_roles` 级联；资源 `created_by` SET NULL） | 登录 + `system:user:manage` |

**角色 `/api/v1/roles`**

| 方法 | 路径 | 说明 | V2 鉴权 |
|---|---|---|---|
| GET | `/roles/search` | 分页搜索角色 | 登录 |
| POST | `/roles` | 创建角色（code, name, description） | 登录 + `system:role:manage` |
| GET | `/roles/{role_id}` | 角色详情（含 permissions） | 登录 |
| GET | `/roles/` | 角色全量列表 | 登录 |
| PUT | `/roles/{role_id}` | 更新角色（name, description） | 登录 + `system:role:manage` |
| DELETE | `/roles/{role_id}` | 删除角色（`is_system=true` → 业务错误拒绝） | 登录 + `system:role:manage` |
| PUT | `/roles/{role_id}/permissions` | 分配角色权限（`permission_ids`） | 登录 + `system:role:manage` |

**权限 `/api/v1/permissions`**

| 方法 | 路径 | 说明 | V2 鉴权 |
|---|---|---|---|
| GET | `/permissions/search` | 分页搜索权限 | 登录 |
| GET | `/permissions/{permission_id}` | 权限详情 | 登录 |
| GET | `/permissions/` | 权限全量列表 | 登录 |
| POST | `/permissions` | 创建权限（code, name, description, module） | 登录 + `system:permission:manage` |
| PUT | `/permissions/{permission_id}` | 更新权限 | 登录 + `system:permission:manage` |
| DELETE | `/permissions/{permission_id}` | 删除权限 | 登录 + `system:permission:manage` |

**审计 `/api/v1/audit-logs`（V2 新增）**

| 方法 | 路径 | 说明 | V2 鉴权 |
|---|---|---|---|
| GET | `/audit-logs` | 分页查询审计日志；query：`username`、`module`、`start`、`end` 均可选 + `page/page_size` | 登录 + `system:audit:view` |

### 2.3 Schema 变更（V2）

| Schema | 变更 |
|---|---|
| `RoleRead` | 新增 `is_system: bool`（前端角色页展示「内置」徽标、置灰删除） |
| `PermissionCreate/Update/Read` | 新增 `module: str | None`（权限页模块筛选/分组） |
| `UserMeRead`（新） | `{ user: UserRead, roles: list[RoleRead], permission_codes: list[str] }`（`GET /users/me` 返回） |
| `AuditLogRead`（新） | `id, user_id, username, action, module, target_id, detail, ip_address, created_at` |

### 2.4 业务规则（V2）

- **内置角色删除守卫**：`RoleService.delete_role` 先查角色 `is_system`，为 true 抛 `BizException`（规划码 `35002`「内置角色不可删除」，见 rbac-plan §2.5）。
- **创建用户密码**：`len(password) >= 8`，否则业务错误；编辑/登录不做。
- **错误码**（现状 + 规划）：

| 业务码 | message | 出处 / 触发 |
|---|---|---|
| `400` | 用户名已存在 / 邮箱已存在 | `UserService.create_user`（现状） |
| `404` | 用户不存在 | `UserService.get_user`（现状） |
| `30001` | 用户不存在 | `UserService.assign_roles`（现状） |
| `30002` | 有部分角色不存在 | `UserService.assign_roles`（现状） |
| `30001` | 权限码已存在 | `PermissionService.create_permission`（现状） |
| 无数字码（默认 400） | 角色 xx 已经存在 / 不存在 / 权限 ID 列表中包含无效 ID | `RoleService`（现状以无 code 的 `BizException` 抛错，V2 规范为数字码） |
| `35001`（规划） | 角色不存在 | `RoleService` |
| `35002`（规划） | 内置角色不可删除 | `RoleService.delete_role`：`is_system=true` |
| `40301` | 无权限 | `require_permission`（rbac-plan） |
- **审计写入**：用户/角色/权限的全部写操作（`POST/PUT/DELETE`）写 `audit_logs`：
  - 创建用户 → `create` + `module=user`；分配角色 → `update` + `module=user`；删除用户 → `delete` + `module=user`；
  - 角色增/改/删 → `create/update/delete` + `module=role`；分配权限 → `update` + `module=role`；
  - 权限增/改/删 → `create/update/delete` + `module=permission`。
- **删除用户**：`user_roles` 级联清理；其名下资源 `created_by` 由外键 `ON DELETE SET NULL` 置空 → 变为公共资源（不阻塞删除）。
- 角色权限变更实时生效（服务端实时查库，见 rbac-plan）。

### 2.5 前端架构

| 文件 | 说明 |
|---|---|
| `app/src/pages/system/Users.tsx` | 用户管理：分页搜索、创建用户、分配角色、删除 |
| `app/src/pages/system/Roles.tsx` | 角色管理：分页搜索、角色 CRUD、分配权限（权限矩阵/勾选） |
| `app/src/pages/system/Permissions.tsx` | 权限管理：分页搜索、模块筛选、权限 CRUD、遗留码标注 |
| `app/src/pages/system/Audit.tsx` | 审计日志：V2 改为调用真实接口 `GET /audit-logs`，筛选 username/module/start/end + 分页 |
| `app/src/pages/system/ApiKeys.tsx` / `Alerts.tsx` / `Settings.tsx` | 存量 Mock 页面（本期不改造） |
| `app/src/services/api/system.ts` | `getUsers / createUser / deleteUser / assignUserRoles / getCurrentUser / getRoles / searchRoles / createRole / updateRole / deleteRole / assignRolePermissions / getPermissions / searchPermissions / createPermission / updatePermission / deletePermission`；V2 新增 `getAuditLogs(params)` |
| `app/src/services/system.ts` | Mock/API 切换导出 |
| `app/src/App.tsx` | 路由：`/system/users`、`/system/roles`、`/system/permissions`、`/system/api-keys`、`/system/audit`、`/system/alerts`、`/system/settings` |
| `app/src/layouts/DashboardLayout.tsx` | 侧边栏「系统管理」组（按 `system:*` 权限显隐，见 rbac-plan） |

---

## 3. UI 设计（页面设计）

### 3.1 静态原型与设计规范

- 原型：`docs/ui/v9_system.html`（系统管理：用户管理 / 角色权限 / API 密钥 / 审计日志 / 告警规则 / 系统配置 六区块）。
- 设计规范：`docs/design/ui/ChenguangAgentDesign.md` + `app/docs/09-系统管理.md`、`app/docs/布局设计说明.md`。
- 通用版式：左侧 240px 深色侧边栏 + 顶部面包屑 + 内容区（浅灰底 `#F1F5F9`、白卡片、圆角 8px、表头固定、行 hover）。

### 3.2 页面清单与路由

| 路由 | 页面 | 内容 | V2 摘要 |
|---|---|---|---|
| `/system/users` | 用户管理 | 搜索、分页、创建、分配角色、删除 | 创建→ `system:user:manage` 显隐；密码 ≥ 8 |
| `/system/roles` | 角色管理 | 角色列表、权限矩阵分配、内置角色保护 | `is_system` 徽标 + 删除置灰 |
| `/system/permissions` | 权限管理 | 权限 CRUD、模块标签/筛选、遗留码标注 | `module` 字段 + 「遗留码」标签 |
| `/system/audit` | 审计日志 | 时间范围/用户/操作/模块筛选、分页 | **V2 切真实接口** `GET /audit-logs` |
| `/system/api-keys` | API 密钥 | 存量 Mock | 本期不改造 |
| `/system/alerts` | 告警规则 | 存量 Mock | 本期不改造 |
| `/system/settings` | 系统配置 | 存量 Mock | 本期不改造 |

### 3.3 用户管理页线框（`/system/users`）

```
┌──────────────────────────────────────────────────────────┐
│ 用户管理                                    [+ 添加用户]   │
│ [搜索框________]  [角色筛选 ▼]  [状态筛选 ▼]               │
├──────────────────────────────────────────────────────────┤
│ 用户名   邮箱            角色    状态   最后登录    操作     │
│ admin    admin@cg.ai    管理员   启用   刚刚      分配角色… │
│ 张三     zhang@cg.ai    运营     启用   1 小时前  …        │
│ 李四     li@cg.ai       运营     禁用   3 天前    …        │
├──────────────────────────────────────────────────────────┤
│ 共 N 条                                      < 1 2 3 >  │
└──────────────────────────────────────────────────────────┘
```

- 「添加用户」弹窗字段：用户名、邮箱、初始密码（≥ 8 位校验提示）、角色。
- 行操作：分配角色（弹窗多选角色）、删除（`AlertDialog` 二次确认）。

### 3.4 角色管理页线框（`/system/roles`）

- 上半：角色表格（名称、描述、用户数、`内置`徽标、操作：编辑/查看/分配权限/删除）。
- 下半：权限矩阵（按 `module` 分组，勾选 `permissions.code`；保存调用 `PUT /roles/{id}/permissions`）。
- 内置角色（`is_system=true`）：删除按钮置灰，Tooltip「内置角色不可删除」。
- 详细线框见 rbac-plan.md §3.3。

### 3.5 权限管理页（`/system/permissions`）

- 统计卡片：总权限数 + 各模块数量；搜索 + 模块筛选；表格列：ID / 模块标签 / 权限编码 / 名称 / 描述 / 操作。
- 创建/编辑弹窗：code（`module:action` 规范提示）、name、description、module。
- `module` 为空的旧数据展示「遗留码」标签（灰色 Badge）。

### 3.6 审计日志页（`/system/audit`，V2 改造）

```
┌──────────────────────────────────────────────────────────┐
│ 审计日志                                                  │
│ [用户：username] [模块 ▼] [start ~ end 时间范围]  [查询]     │
├──────────────────────────────────────────────────────────┤
│ 时间            用户   操作       模块      详情          │
│ 14:32:15       admin   login_success  auth   IP:10.0.0.1  │
│ 14:30:22       张三    update      role     给运营改权限   │
│ 14:28:10       admin   delete      agent    删除 Agent#12 │
├──────────────────────────────────────────────────────────┤
│ 共 N 条                                      < 1 2 3 >  │
└──────────────────────────────────────────────────────────┘
```

- 数据源：`GET /audit-logs?page&page_size&username&module&start&end`（需要 `system:audit:view`）。
- 角色/权限筛选弹窗：`AlertDialog`；空态：无匹配记录提示。

---

## 4. 数据库设计

### 4.1 概念模型（类图）

```mermaid
classDiagram
    class User {
        +bigint id
        +string username
        +string email
        +string hashed_password
        +boolean is_active
        +boolean is_superuser
        +datetime last_login
    }
    class Role {
        +bigint id
        +string code
        +string name
        +string description
        +boolean is_system
    }
    class Permission {
        +bigint id
        +string code
        +string name
        +string description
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

    User "1" -- "*" Role : user_roles
    Role "1" -- "*" Permission : role_permissions
    User "0..1" -- "*" AuditLog : 操作者
```

### 4.2 物理模型（ER 模型）

```mermaid
erDiagram
    users ||--o{ user_roles : "user_id"
    roles ||--o{ user_roles : "role_id"
    roles ||--o{ role_permissions : "role_id"
    permissions ||--o{ role_permissions : "permission_id"
    users |o--o{ audit_logs : "user_id (可空)"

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
        boolean is_system "V2 新增，默认 false"
        datetime created_at
        datetime updated_at
    }
    permissions {
        bigint id PK
        varchar code UK
        varchar name
        varchar description
        varchar module "V2 新增，可空"
        datetime created_at
        datetime updated_at
    }
    user_roles {
        bigint user_id PK,FK "ON DELETE CASCADE"
        bigint role_id PK,FK "ON DELETE CASCADE"
    }
    role_permissions {
        bigint role_id PK,FK "ON DELETE CASCADE"
        bigint permission_id PK,FK "ON DELETE CASCADE"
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
```

> 说明：API 密钥（`api_keys`）、告警规则（`alert_rules` / `alerts`）、系统配置（`system_settings`）仅存在于前端 Mock 层（`app/src/services/types/system.ts`），**V2 不建表、不设接口**；如后续实施按该类型补物理模型。

### 4.3 表结构说明

**users**：字段同 auth-plan §4.3（不变）。
**roles**：`id` PK；`code VARCHAR(100) UNIQUE NOT NULL`；`name VARCHAR(100) NOT NULL`；`description VARCHAR(200) NULL`；`is_system BOOLEAN NOT NULL DEFAULT false`；`created_at / updated_at`。
**permissions**：`id` PK；`code VARCHAR(100) UNIQUE NOT NULL`；`name VARCHAR(100) NOT NULL`；`description VARCHAR(200) NULL`；`module VARCHAR(50) NULL`；`created_at / updated_at`。
**user_roles**：`user_id BIGINT PK FK→users.id CASCADE`；`role_id BIGINT PK FK→roles.id CASCADE`。
**role_permissions**：`role_id BIGINT PK FK→roles.id CASCADE`；`permission_id BIGINT PK FK→permissions.id CASCADE`。
**audit_logs**：字段见 rbac-plan §4.3。

### 4.4 V2 迁移

- `roles.is_system`、`permissions.module`、`audit_logs` 新表 → 统一在 rbac-plan §4.4 的迁移脚本中创建。
- `init_data.py`：4 内置角色 `is_system=true` + 权限码 seed（幂等）。
- `RoleRead` / `PermissionRead` 补充字段；`UserRead` 不变。
- 存量前端页面无需改结构：Users/Roles/Permissions 页面已对接真实接口，仅增补 `is_system` / `module` 字段展示与按钮置灰。

---

## 5. 实施任务（无代码）

- [ ] **Task 1 — 系统管理路由补认证**：users/roles/permissions 全部路由挂 `get_current_user`；写接口挂 `require_permission("system:*")`。
- [ ] **Task 2 — 字段与守卫**：`RoleRead.is_system`；`PermissionRead.module`；`RoleService.delete_role` 对 `is_system=true` 拒绝（`35002` 规划码）；角色模块错误码规范为数字码（`35001` 起）。
- [ ] **Task 3 — 用户创建密码校验 + 审计写入**：`POST /users` 校验密码 ≥ 8；系统管理写操作写 `audit_logs`。
- [ ] **Task 4 — 审计查询接口**：新增 `src/modules/audit`（model/repository/service/api），`GET /audit-logs` 支持 username/module/start/end + 分页，挂 `system:audit:view`。
- [ ] **Task 5 — 前端改造**：角色页内置徽标/删除置灰；权限页 module 筛选与「遗留码」标签；审计页切真实接口（apiClient + 分页筛选）。
- [ ] **Task 6 — 验收回归**：匿名写接口 401；无 `system:*` 登录用户写 → 40301；有权限者可完成用户/角色/权限管理。

---

## 6. 验收标准

- [ ] 匿名调 `POST /users`、`PUT /roles/{id}/permissions` → 401；登录但无 `system:*` → 40301。
- [ ] 持有 `system:user:manage` 可创建/删除用户、分配角色；`system:role:manage` 可改角色权限并即时生效；`system:permission:manage` 可 CRUD 权限。
- [ ] 内置角色 `is_system=true` 删除被拒；前端删除按钮置灰。
- [ ] 权限管理页可按 `module` 筛选并展示「遗留码」标签。
- [ ] `/system/audit` 显示真实审计日志，筛选 `username`/`module`/`start`/`end` 与分页可用；无 `system:audit:view` 时菜单不可见。
- [ ] 删除用户成功：`user_roles` 已清空、其名下资源 `created_by` 变 NULL、用户不被资源阻塞。
- [ ] 审计可查到：用户删除、角色改权限、权限增删等系统管理写操作。
