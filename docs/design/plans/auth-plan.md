# 认证模块计划书（auth-plan.md）

> **基线**：`docs/prd/PROJECT_SPEC_V2.md` §4（认证）、§8（认证验收）；`docs/PROJECT_SPEC.md` §3.5（存量实现）。
> **文档定位**：只写设计文档（架构设计 / UI 设计 / 数据库设计），**不编写代码**。
> **关联**：授权（RBAC）见 [rbac-plan.md](rbac-plan.md)；用户/角色/权限表结构见 [system-plan.md](system-plan.md)。

**Goal:** 固化并增强登录认证链路：验证码 → 密码校验 → JWT；V2 补齐统一登录失败码 `10005`、登录审计、密码策略与 `role_codes` 声明。

**Architecture:** 前后端分离。前端 `app/`（React 19 + TypeScript + Vite，仅 PC Web）；后端 `src/`（Python 3.13 + FastAPI + SQLAlchemy 2.0 async + Pydantic v2）。认证由 `src/modules/auth` + `src/modules/captcha` 承担，`src/core/deps.py` 提供 `get_current_user` 依赖。

**Tech Stack:** React 19 / TypeScript / Vite 7 / React Router v7 / Shadcn UI (Radix) / Tailwind CSS v4 / lucide-react；Python 3.13 / FastAPI / SQLAlchemy 2.0 async / Pydantic v2 / PyJWT (HS256) / bcrypt / Redis (fakeredis) / Pillow+captcha。

**Spec:** `docs/prd/PROJECT_SPEC_V2.md`（§4、§8 认证）、`docs/PROJECT_SPEC.md`（§3.5、§4.5.1）

## 全局约束（Global Constraints）

- 前后端分离，非单体；前端只通过 `/api/v1` 的 REST JSON 接口访问后端；仅 PC Web（不做移动端/小程序）。
- 统一响应 `ResponseSchema { code, message, data }`；业务错误 HTTP 200 + 业务码（`BizException`）；分页 `PageResult`。
- 认证接口：`GET/POST /api/v1/captcha`、`POST /api/v1/auth/login` 匿名可访问；受保护接口依赖 `Depends(get_current_user)`，token 无效/过期/用户不存在/账号禁用 → 业务码 `401`。
- V2 权限码（授权）见 rbac-plan；本模块不涉及权限码拦截。
- 本计划书只产出文档，不写代码。

## 审查重点（Review Focus）

- 登录校验顺序固定「先验证码、后密码」；验证码失败/过期后该 `captcha_key` 必须立即作废、不可复用。
- 用户名不存在与密码错误必须返回**同一**业务码 `10005` + 同一文案「用户名或密码错误」，不得被前端或日志泄露"哪个字段错了"。
- 账号被禁用（`is_active=false`）时：登录返回 `10004`；其**未过期的存量 token** 在下一次请求即返回 401「账号已被禁用」。
- 密码策略只作用于**创建用户**路径（≥ 8 位）；**登录路径不做密码长度校验**（存量 `admin/123456` 必须仍可登录）；`init_data.py` 对管理员口令的升级必须幂等、只重置一次。
- `captcha` 的 Redis key 必须以 `captcha:{uuid}` 存储、TTL 300 秒；验证码校验大小写不敏感。

---

## 1. 模块概述

### 1.1 职责边界

| 项 | 内容 |
|---|---|
| 负责 | 验证码生成/校验、账号密码登录、JWT 签发与校验、`get_current_user` 依赖、登录成功/失败审计、密码策略（创建用户侧） |
| 不负责 | 权限码判断与对象归属（→ rbac-plan）、用户管理 CRUD（→ system-plan）、token 吊销/黑名单（本期不做）、SSO/OAuth/MFA（本期不做） |
| PRD 条款 | §4.1 登录流程、§4.2 会话与鉴权、§4.3 增强项、§8 认证验收 |

### 1.2 存量实现（V2 固化基线）

- 模块：`src/modules/auth`（`api.py / service.py / schema.py`）、`src/modules/captcha`（`api.py / service.py / schema.py`）、`src/core/deps.py`、`src/utils/jwt_utils.py`、`src/utils/password_utils.py`、`src/infra/redis_cache.py`。
- 当前错误码：`10001` 验证码不存在或已过期、`10002` 验证码错误、`10002` 用户不存在、`10003` 密码错误、`10004` 用户已被禁用（**V2 起「用户不存在/密码错误」合并为 `10005`**，见 §2.4）。
- 当前 JWT payload：`{ sub, username, email, exp, iat }`（**V2 起增加 `role_codes`**）。

---

## 2. 架构设计

### 2.1 后端架构

```
src/
├── core/deps.py                    # get_current_user（V2 同文件新增 require_permission）
├── utils/jwt_utils.py              # encode_jwt / verify_jwt（HS256，30 分钟）
├── utils/password_utils.py         # bcrypt 加密/校验
├── infra/redis_cache.py            # Redis 客户端（验证码）
└── modules/
    ├── captcha/{api,service,schema}.py
    ├── auth/{api,service,schema}.py
    └── user/{model,repository}.py  # users 表读取（get_by_username / get）
```

**登录时序（PRD §4.1 固定顺序）**

```
POST /api/v1/auth/login
  │
  ├─1. 校验 captcha_key / captcha_code（Redis: captcha:{uuid}，TTL 300s，大小写不敏感）
  │     ├─ 不存在/过期 → BizException(10001)
  │     └─ 不匹配     → BizException(10002) 且 立即 DEL captcha:{uuid}（一次性）
  ├─2. 按 username 查 users
  │     ├─ 不存在        → BizException(10005)「用户名或密码错误」
  │     ├─ is_active=false → BizException(10004)「用户已被禁用」
  │     └─ bcrypt 校验失败 → BizException(10005)「用户名或密码错误」
  ├─3. 更新 users.last_login = now
  ├─4. 签发 JWT: payload = { sub: str(user_id), username, email, role_codes: [角色 code...] }
  ├─5. 写 audit_logs: action=login_success|login_fail, module=auth, username, ip_address
  └─6. 返回 { code:200, data: { access_token, token_type: "bearer" } }
```

### 2.2 接口清单（后端）

| 方法 | 路径 | 说明 | 请求 | 响应 data | 鉴权 |
|---|---|---|---|---|---|
| GET | `/api/v1/captcha` | 生成验证码：4 位随机字符 + UUID key，Redis `captcha:{uuid}` TTL 300s，`0/1/5` 已剔除易混字符 | – | `{ key, image }`（image 为 `data:image/png;base64,...`） | 匿名 |
| POST | `/api/v1/captcha` | 校验验证码（`CaptchaVerifyRequest{key,code}`） | – | `true` | 匿名 |
| POST | `/api/v1/auth/login` | 登录 | `LoginRequest{username,password,captcha_key,captcha_code}` | `TokenResponse{access_token,token_type}` | 匿名 |
| GET | `/api/v1/users/me` | 当前登录用户 | – | V2 扩展：`{ user, roles[], permission_codes[] }`（见 rbac-plan §2.6） | 登录 |

### 2.3 会话与鉴权（`src/core/deps.py: get_current_user`）

1. 从 `Authorization: Bearer <token>` 提取 token（`OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")`）。
2. `verify_jwt(token)` 失败 → `BizException(401, "未登录或 token 已过期")`。
3. `payload["sub"]` → `user_id` → `db.get(User, user_id)`：用户不存在 → `401 "用户不存在"`；`is_active=false` → `401 "账号已被禁用"`（**禁用即时生效**：不依赖 token 是否过期）。
4. 返回完整 `User` 对象（`roles` 关系 `lazy="selectin"` 立即加载）。
5. 前端：`apiClient` 自动注入 `Authorization`；任何业务 `code=401` → 清 token → 跳 `/login`。**现状**：`client.ts` 只在 `res.status === 401`（HTTP 状态码）时清 token 跳转，后端业务 401 是 HTTP 200 + body `code=401`，当前未处理——列为 V2 前端改造项（见 §2.6、§5 Task 6）。
6. 退出登录：前端清除本地 token 即可；本期不做服务端黑名单/吊销。

### 2.4 错误码表（认证相关）

| 业务码 | HTTP | message | 触发点 | 备注 |
|---|---|---|---|---|
| `10001` | 200 | 验证码不存在或已过期 | captcha 校验 | 存量 |
| `10002` | 200 | 验证码错误 | captcha 校验 | 存量；该 key 立即作废，不得复用 |
| `10004` | 200 | 用户已被禁用 | 登录 | 存量，保持可区分（提示联系管理员） |
| `10005` | 200 | 用户名或密码错误 | 登录 | **V2 新增**：合并原「用户不存在(10002) / 密码错误(10003)」，防用户枚举；不复用 10002 |
| `401` | 200 | 未登录或 token 已过期 / 用户不存在 / 账号已被禁用 | `get_current_user` | 存量行为不变 |

### 2.5 V2 增强项

| 项 | 设计 |
|---|---|
| 登录审计 | 登录成功/失败均写 `audit_logs`（见 §4.3）；`action` ∈ `login_success / login_fail`，`module=auth`，`username` 冗余记录，`ip_address` 取请求源 IP；登录失败时 `user_id` 可空 |
| 账号禁用即时生效 | 已有逻辑（`get_current_user` 每次查库判 `is_active`）；列为验收回归项 |
| 密码策略 | 仅**创建用户**（`POST /api/v1/users`，见 system-plan）校验 `len(password) >= 8`，不做复杂度；**登录路径不做长度校验**；`init_data.py` 将默认管理员口令升级为 ≥ 8 位并**只重置一次**（幂等：检测到已升级则跳过） |
| JWT 增加 `role_codes` | `payload["role_codes"] = [r.code for r in user.roles]`；仅用于前端展示/菜单渲染，**服务端授权实时查库，不读 JWT**（rbac-plan） |
| 验证码一次性 | 验证码校验失败（或成功）后 `DEL captcha:{uuid}`，旧 key 不可复用 |

### 2.6 前端架构

| 文件 | 职责 |
|---|---|
| `app/src/pages/Login.tsx` | 登录页（无侧边栏）：用户名/密码/验证码表单 + 验证码图片点击刷新 + 错误提示 + loading |
| `app/src/components/AuthGuard.tsx` | 路由守卫：未登录（`authService.isLoggedIn()` 为 false）重定向 `/login` |
| `app/src/services/auth.ts` | Mock/API 切换入口：`authService = USE_MOCK ? mock : api` |
| `app/src/services/api/auth.ts` | `getCaptcha()` → `GET /captcha`；`login(...)` → `POST /auth/login`，成功后 `tokenStorage.set(token)` |
| `app/src/services/mock/auth.ts` | Mock 模式：前端自生成 4 位验证码、直接生成 mock token |
| `app/src/services/api/client.ts` | fetch 封装：自动注入 `Authorization: Bearer <token>`；**现状仅 HTTP 401**（`res.status === 401`）清 token 跳 `/login`；**V2 改造**：业务 `code=401`（HTTP 200）同样清 token 跳 `/login`；`code !== 200` 抛 `Error(message)` |
| `app/src/App.tsx` | `/login` 在 `DashboardLayout` 外；其余路由由 `AuthGuard` 包裹 |
| `app/src/layouts/DashboardLayout.tsx` | 用户头像下拉「退出登录」→ `authService.logout()` → 回 `/login` |

V2 增补：登录成功/`/users/me` 获取后，将 `roles[] / permission_codes[]` 写入 `AuthContext`（实现见 [rbac-plan.md](rbac-plan.md) §2.7）。

---

## 3. UI 设计（页面设计）

### 3.1 静态原型

- 本模块页面为 `/login` 登录页；设计规范沿用 `docs/design/ui/ChenguangAgentDesign.md`（主色 `#2C3E50`、强调 `#EFA47F`、辅助 `#1ABC9C`、中性 `#F5F5F5`、衬线强调 `#D7393B`）。
- 现有静态原型 `docs/ui/v1_dashboard.html` ~ `v9_system.html` 覆盖 9 个登录后模块；登录页原型由下列线框定义（UI 设计阶段按此产出独立静态 HTML）。

### 3.2 页面线框（`/login`）

```
┌──────────────────────────────────────────────────────┐
│            （渐变背景：blue-50 → white → purple-50）   │
│                                                      │
│                 [ Bot 图标 64×64 ]                    │
│                  辰光 Agent                           │
│              企业级智能Agent管理平台                    │
│                                                      │
│       ┌──────────────────────────────────┐          │
│       │ 登录                              │          │
│       │ 使用您的账户登录平台               │          │
│       │                                  │          │
│       │ 用户名 [ 👤 ________________ ]    │          │
│       │ 密码   [ 🔒 ________________ ]    │          │
│       │ 验证码 [ ____ ] [ 图片 ] [ ⟳ ]    │          │
│       │                                  │          │
│       │ [         登 录（loading…）     ]  │          │
│       │ (错误提示文字，红色)               │          │
│       └──────────────────────────────────┘          │
└──────────────────────────────────────────────────────┘
```

### 3.3 组件与交互

| 元素 | 组件 | 交互 / 状态 |
|---|---|---|
| 品牌区 | 图标（lucide `Bot`）+ 标题 + 副标题 | 静态 |
| 登录卡片 | Shadcn `Card / CardHeader / CardTitle / CardDescription / CardContent` | 居中、`max-w-md`、`shadow-xl` |
| 用户名/密码 | `Label + Input`（左侧 `User` / `Lock` 图标） | 空校验：未填提示「请输入用户名和密码」 |
| 验证码输入 + 图片 | `Input` + 图片 + 刷新按钮（`RefreshCw`） | 页面加载自动获取；点击图片/刷新按钮重新获取；登录失败后自动刷新并清空输入 |
| 提交按钮 | `Button`（`type=submit`） | loading 时禁用防重复提交；`Enter` 可提交 |
| 错误提示 | 红色文本 / `Alert` | 显示后端 `message`（例如「用户名或密码错误」「用户已被禁用」） |
| 登录成功 | – | 存 token → `navigate('/', { replace: true })` |
| 已登录访问 `/login` | – | 自动重定向 `/` |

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

    User "1" -- "*" Role : 用户角色 user_roles
    Role "1" -- "*" Permission : 角色权限 role_permissions
    User "0..1" -- "*" AuditLog : 操作者(登录失败可空)
```

> 验证码不落库：Redis key `captcha:{uuid}` → 4 位验证码，TTL 300 秒。

### 4.2 物理模型（ER 模型）

```mermaid
erDiagram
    users ||--o{ user_roles : "拥有"
    roles ||--o{ user_roles : "属于"
    roles ||--o{ role_permissions : "拥有"
    permissions ||--o{ role_permissions : "属于"
    users |o--o{ audit_logs : "产生(user_id 可空)"

    users {
        bigint id PK "主键，自增"
        varchar username UK "用户名，唯一索引"
        varchar email UK "邮箱，唯一索引"
        varchar hashed_password "bcrypt 哈希"
        boolean is_active "是否启用，默认 true"
        boolean is_superuser "超管标记，默认 false"
        datetime last_login "最后登录时间，可空"
        datetime created_at "创建时间"
        datetime updated_at "更新时间"
    }
    roles {
        bigint id PK
        varchar code UK "角色编码，唯一"
        varchar name "角色名称"
        varchar description "描述，可空"
        boolean is_system "V2 内置角色标记，默认 false"
        datetime created_at
        datetime updated_at
    }
    permissions {
        bigint id PK
        varchar code UK "权限编码，唯一"
        varchar name "权限名称"
        varchar description "描述，可空"
        varchar module "V2 所属模块，可空"
        datetime created_at
        datetime updated_at
    }
    user_roles {
        bigint user_id PK,FK "users.id，ON DELETE CASCADE"
        bigint role_id PK,FK "roles.id，ON DELETE CASCADE"
    }
    role_permissions {
        bigint role_id PK,FK "roles.id，ON DELETE CASCADE"
        bigint permission_id PK,FK "permissions.id，ON DELETE CASCADE"
    }
    audit_logs {
        bigint id PK
        bigint user_id FK "users.id，可空（登录失败无用户）"
        varchar username "冗余用户名"
        varchar action "login_success|login_fail|create|update|delete"
        varchar module "auth 等"
        bigint target_id "目标资源 ID，可空"
        text detail "JSON 文本，可空"
        varchar ip_address "来源 IP，可空"
        datetime created_at "记录时间"
    }
```

### 4.3 表结构说明

**users**（存量表，V2 不改结构；仅登录时更新 `last_login`）

| 字段 | 类型 | 约束 | 默认 | 说明 |
|---|---|---|---|---|
| `id` | BIGINT（SQLite: INTEGER） | PK, AUTO_INCREMENT | – | 主键 |
| `username` | VARCHAR(50) | NOT NULL, UNIQUE, INDEX | – | 用户名 |
| `email` | VARCHAR(100) | NOT NULL, UNIQUE, INDEX | – | 邮箱 |
| `hashed_password` | VARCHAR(255) | NOT NULL | – | bcrypt 密码哈希 |
| `is_active` | BOOLEAN | NOT NULL | `true` | 是否启用（禁用即 401/10004） |
| `is_superuser` | BOOLEAN | NOT NULL | `false` | 超级管理员（跳过全部权限检查） |
| `last_login` | DATETIME | NULL | – | 最后登录时间 |
| `created_at` / `updated_at` | DATETIME | NOT NULL | now() | 由 `BaseModel` 自动维护 |

**audit_logs**（V2 新增表，登录审计使用；字段定义与 rbac-plan 一致）

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| `id` | BIGINT | PK, AUTO_INCREMENT | 主键 |
| `user_id` | BIGINT | NULL, FK → users.id (SET NULL) | 登录失败时为空 |
| `username` | VARCHAR(100) | NULL, INDEX | 冗余记录，登录失败可查 |
| `action` | VARCHAR(50) | NOT NULL, INDEX | `login_success` / `login_fail` / `create` / `update` / `delete` |
| `module` | VARCHAR(50) | NOT NULL, INDEX | `auth` / `user` / `role` / `permission` / `agent` / `model` / `prompt` / `knowledge` / `tool` / `conversation` |
| `target_id` | BIGINT | NULL | 目标资源 ID（登录事件为空） |
| `detail` | TEXT | NULL | JSON 文本（如 `{"result":"fail","reason":"bad_captcha"}`） |
| `ip_address` | VARCHAR(64) | NULL | 客户端 IP |
| `created_at` | DATETIME | NOT NULL | 记录时间 |

**user_roles / role_permissions**（关联表）：复合主键，外键均 `ON DELETE CASCADE`（详见 system-plan.md）。

### 4.4 V2 迁移

- `users` 表：**无字段变更**（`last_login` 已存在）。
- `audit_logs`：新表（与 rbac-plan §4 是同一张表，由迁移脚本一次创建）。
- `init_data.py`：默认管理员口令一次性升级为 ≥ 8 位（幂等）；写入 4 个内置角色与全量权限码（见 rbac-plan §4.4）。

---

## 5. 实施任务（无代码）

- [ ] **Task 1 — 统一登录失败码 10005**：修改 `src/modules/auth/service.py` 的两处抛错（用户不存在、密码错误）为 `BizException(code=10005, message="用户名或密码错误")`；保留 `10004`（禁用）与 `10001/10002`（验证码）。验证：两分支返回同码同文案。
- [ ] **Task 2 — 验证码一次性作废**：`src/modules/captcha/service.py` 校验失败/成功后 `DEL captcha:{key}`。验证：同 key 二次提交返回 10001。
- [ ] **Task 3 — JWT 增加 role_codes**：登录签发 payload 增加 `role_codes`（用户全部角色 code 列表）。验证：解码 token 可见该字段且 `sub` 仍为 str。
- [ ] **Task 4 — 登录审计**：`AuthService.login` 成功/失败分支写 `audit_logs`（`action=login_success|login_fail`、`module=auth`、`username`、`ip_address`；失败时 `user_id` 为空）。需在 api 层取请求 IP 传入 service。
- [ ] **Task 5 — 密码策略**：`POST /api/v1/users`（system 模块）创建用户时校验 `len(password) >= 8`；登录路径不改；`init_data.py` 幂等升级默认管理员口令。
- [ ] **Task 6 — 前端回归与改造**：登录失败沿用后端 `message`；失败后自动刷新验证码；**改造 `apiClient`：业务 `code=401`（HTTP 200）也清 token 跳 `/login`（现状仅处理 HTTP 401）**；登录后拉 `GET /users/me` 填充 `AuthContext`。
- [ ] **Task 7 — 回归验证**：禁用账号旧 token 下一次请求 401。

---

## 6. 验收标准（对应 PRD §8 认证）

- [ ] 错误验证码不能登录，且该 key 立即作废、不可复用。
- [ ] 用户名不存在 / 密码错误均返回 `10005`「用户名或密码错误」（文案不可区分两者）；账号禁用仍返回 `10004`。
- [ ] 登录后 token 30 分钟内可用；`GET /users/me` 返回用户 + 角色 + 权限码。
- [ ] 禁用账号的存量 token 下一次请求即返回 401（「账号已被禁用」）。
- [ ] 登录成功/失败均可在 `audit_logs` 查到（username、结果、IP、时间）。
- [ ] 存量种子账号 `admin/123456` 在密码策略上线后仍可登录（登录路径不做长度校验）。
