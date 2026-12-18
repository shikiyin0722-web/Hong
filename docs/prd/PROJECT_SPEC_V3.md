# 辰光Agent平台 — 需求说明书 V3（Full Version，PROJECT_SPEC V3）

> 本文档为**全量需求基线**，由以下两份文档整合而成：
> - `docs/PROJECT_SPEC_V1.md`（V1 项目说明书：存量架构、认证链路、业务模块、开发规范）
> - `docs/prd/PROJECT_SPEC_V2.md`（V2 增量 PRD：RBAC 授权 + 智能助手占位）
>
> 冲突时以本文档（V3）为准。V1 / V2 保留为历史文档，不再作为开发基线。
> 配套设计文档：模块计划书位于 `docs/design/plans/`（`README.md` + 12 份 `[模块]-plan.md`），UI 原型位于 `docs/ui/v1~v9`。

---

## 1. 版本信息

| 项 | 内容 |
|---|---|
| 文档版本 | V3.0 |
| 日期 | 2026-12-18 |
| 状态 | 草案（待双轨审查） |
| 基线 | V1（`docs/PROJECT_SPEC_V1.md`）+ V2（`docs/prd/PROJECT_SPEC_V2.md`） |
| 范围 | 全量：存量功能基线 + RBAC 授权能力 + 智能助手占位 |

**整合说明**：V3 将 V1 的存量能力（登录认证、用户/角色/权限管理、Agent/模型/Prompt/知识库/工具/对话日志/数据统计/系统管理）与 V2 的增量需求（权限码两层授权、对象归属、内置角色、审计、智能助手占位）合并为一份自包含需求说明书。V1 中"开发状态"与"待实现清单"已按当前代码库现状刷新。

---

## 2. 项目概述与目标

### 2.1 平台定位

辰光Agent平台是一个**企业级 AI Agent 管理平台**，提供 Agent 全生命周期管理、知识库（RAG）管理、Prompt 工程、模型管理、工具编排、对话日志分析与统计等能力。项目采用**前后端分离**架构（非单体）：

- **前端**：React 19 + TypeScript + Vite 7，位于 `app/`，**仅 PC Web**（不做鸿蒙/Android/iOS/微信小程序）
- **后端**：Python 3.13 + FastAPI（异步）+ SQLAlchemy 2.0 + Pydantic v2，位于 `src/`
- **数据库**：MySQL（生产）/ SQLite（本地 `chenguang.db`）；**缓存**：Redis（本地 fakeredis）；**对象存储**：MinIO（知识库文档）
- **数据库迁移**：Alembic；**认证**：JWT（HS256，30 分钟）

### 2.2 开发状态（V3 刷新，2026-12-18）

| 层 | 状态 |
|---|---|
| 后端 — 认证 / 验证码 / 用户 / 角色 / 权限 | ✅ 已实现（认证匿名可写问题由 §5 用例二修复） |
| 后端 — Agent / 模型 / 供应商 / Prompt / 知识库 / 工具 | ✅ 已实现 |
| 后端 — RBAC 权限码拦截 + 对象归属 + 审计 | ❌ 本期实施（§5、§6） |
| 后端 — 工作台聚合 / 对话日志 / 数据统计 / 审计查询接口 | ❌ 待建（接口契约见 §7 与 `docs/design/plans/`） |
| 前端 — 全部页面 UI + Mock 数据 | ✅ 已实现 |
| 前端 — 对接真实后端 API | 部分完成（认证/系统管理/Agent/模型/Prompt/知识库/工具已对接真实接口；对话日志、数据统计仍为 Mock） |
| 前端 — `AuthContext` 权限落地 / 403 页 / 助手气泡 | ❌ 本期实施（§5.2.6、§5.3） |

### 2.3 本期目标与成功标准

1. 【认证】固化并完善现有登录能力（§5 用例一）。
2. 【授权】建立"权限码 + 对象归属"两层授权判断（§5 用例二）：
   - `viewer` 角色用户登录后只读可见全平台资源，所有写接口返回 `40301`/`40302`，前端按钮/菜单不可见；
   - 用户无法编辑/删除/发布他人创建的 Agent/知识库（超管除外）；读操作不受归属限制；
   - 管理后台可"给角色勾权限"并即时生效。
3. 【智能助手】本期只定形态、占位不实现（§5 用例三，二期落地）。

---

## 3. 范围

### 3.1 本期做（In Scope）

- 认证用例的固化 + 增强（§5.1）。
- 权限码体系、内置角色、API 层权限拦截、对象归属规则（§5.2）。
- 系统管理接口（users/roles/permissions）补登录 + 权限码拦截（现状匿名可写，§5.2.5）。
- 前端按权限隐藏菜单/按钮（`AuthContext`），`/users/me` 返回权限集；`/system/audit` 页对接真实审计接口（§5.2.6）。
- 审计日志（最小集，§5.2.6）。
- 智能助手入口与接口形态定义，不做实现（§5.3）。

### 3.2 本期不做（Out of Scope）

- 智能助手功能本体（对话、Agent 路由、流式输出）——二期需求。
- 资源显式共享（把某资源共享给指定用户/角色）——二期实现（预留 `resource_shares` 概念）。
- 团队/项目级资源隔离；SSO/OAuth、多因素认证；API 限流、密码复杂度、登录 IP 封禁。
- 系统管理下 api-keys / alerts / settings 三个存量 Mock 页面的真实接口（维持 Mock，不建表不建接口）。

### 3.3 反目标（Anti-goals）

- 不改造存量已通过的接口行为（除新增权限拦截外，原 200 语义、分页结构、响应格式不变）。
- 不改动 `users / roles / permissions / user_roles / role_permissions` 既有表的既有字段，只允许新增字段。

---

## 4. 存量功能基线（V1 固化，保持有效）

> 本章概括 V1 已交付能力；细节以 `docs/PROJECT_SPEC_V1.md` 对应章节与代码为准。

### 4.1 登录认证链路（V1 实现，用例一增强）

- 验证码：`GET/POST /api/v1/captcha`，4 位随机字符 + UUID key，Redis `captcha:{uuid}` TTL 300s。
- 登录：`POST /api/v1/auth/login`（`{username, password, captcha_key, captcha_code}`）→ 先验证码后密码 → JWT（HS256，30 分钟，payload `sub`=user_id）。
- 鉴权：`Depends(get_current_user)` 从 `Authorization: Bearer <token>` 解析；业务异常 `BizException`（HTTP 200 + body 业务码）。

### 4.2 系统管理（用户/角色/权限）

- `users / roles / permissions / user_roles / role_permissions` 五张表 + CRUD 接口；`GET /users/me`；用户分配角色、角色分配权限。
- 前端 `/system/users`、`/system/roles`、`/system/permissions` 已对接真实接口；`/system/api-keys`、`/system/alerts`、`/system/audit`（Mock，V3 切真实接口）、`/system/settings` 为 Mock 页面。

### 4.3 业务模块（后端已实现 + 前端全量页面）

| 模块 | 后端接口（`/api/v1` 前缀） | 前端路由 | 状态 |
|---|---|---|---|
| Agent 管理 | `POST/GET /agents`、`GET /agents/{id}`、`PUT/DELETE /agents/{id}`、`/agents/{id}/start`、`/stop`、`/publish`、`/versions`、`/rollback` | `/agents*`（列表/创建/详情/编辑/测试/版本/监控） | 已实现（测试页为前端占位） |
| 模型管理 | `POST/GET/PUT/DELETE /providers`、`/providers/{id}/test`（连接测试，仅此一处 test 端点）；`POST/GET/PUT/DELETE /models` | `/models*`（含 `/models/providers`；`/models/:id/test` 为前端占位路由，未挂后端） | 已实现 |
| Prompt 管理 | `POST/GET/PUT/DELETE /prompts`、`/prompts/{id}/publish`、`/versions`、`/rollback` | `/prompts*` | 已实现 |
| 知识库管理 | `/knowledge-bases` CRUD + `/config`；文档上传/列表/删除/重试；分段列表/编辑/删除；`/retrieval-test` | `/knowledge*` | 已实现（MinIO 存储） |
| 工具管理 | `/tools` CRUD、`/{id}/enable`、`/{id}/disable`、`/{id}/test` | `/tools*` | 已实现 |
| 对话日志 | —（后端待建） | `/conversations*`（前端契约已定义） | 待建 |
| 数据统计 | —（后端待建） | `/analytics*`（前端契约已定义） | 待建 |
| 工作台 | —（后端待建） | `/`（前端契约已定义 5 个 `/dashboard/*` 接口） | 待建 |

**待建模块接口契约**以 `app/src/services/api/` 现有封装与 `docs/design/plans/`（dashboard / conversation / analytics / system / rbac 各计划书）为准。

### 4.4 前端架构基线

- 技术栈：React 19 / TypeScript / Vite 7 / React Router v7 / Shadcn UI (Radix) / Tailwind CSS v4 / lucide-react；无全局状态库（V3 新增 `AuthContext`，不引入状态管理库）。
- **Mock/API 双实现**：`services/<module>.ts` 按 `VITE_USE_MOCK` 切换 `mock/*` 与 `api/*`；`apiClient`（fetch 封装）自动注入 Bearer token。
- 页面结构：`pages/<module>/` + `DashboardLayout`（侧边栏 240px + 面包屑 + 内容区）；路由全集见 `app/src/App.tsx` 与 `docs/design/plans/README.md`。

---

## 5. 需求用例

### 5.1 用例一：认证（登录）

**原则：固化现有行为为规格，不推倒重来。**

**登录流程（固化）**
1. 前端调 `GET /api/v1/captcha` 获取验证码（4 位字符 + UUID key，Redis 5 分钟过期）。
2. 提交 `POST /api/v1/auth/login`：`{username, password, captcha_key, captcha_code}`。
3. 校验顺序固定：**先验证码、后密码**；验证码错误/过期 → 业务错误码（HTTP 200），且该 key 立即作废、不得复用。
4. 用户名不存在或密码错误 → 统一业务码 `10005`「用户名或密码错误」（不区分两者，防用户枚举；不复用 `10002`——已被"验证码错误"占用）。账号禁用仍单独返回 `10004`「用户已被禁用」（保持可区分）。
5. 校验通过 → 签发 JWT（HS256，30 分钟；payload 含 `sub`=user_id，**新增 `role_codes` 字段**，见 §5.2.4），更新 `users.last_login`，返回 token。

**会话与鉴权（固化 + 增强）**
- 受保护接口经 `Authorization: Bearer <token>` 鉴权；token 无效/过期/用户不存在/账号禁用 → 业务码 `401`。
- 前端 `apiClient` 自动注入 token；业务 `code=401` → 清 token 并跳转 `/login`（**现状仅处理 HTTP 状态码 401，V3 须补业务码 401 分支**，见 `docs/design/plans/auth-plan.md` §2.3）。
- 退出登录 = 前端清除本地 token（本期不做服务端吊销/黑名单）。

**增强项（新增）**
- **登录审计**：登录成功/失败均写 `audit_logs`（§5.2.6，至少记录用户名、结果、IP、时间）。
- **账号禁用即时生效**：`is_active=false` 用户的未过期 token 下一次请求即被拒绝（列为验收项）。
- **密码策略**：仅创建用户（`POST /users`）时校验密码非空且长度 ≥ 8，不做复杂度；登录路径不校验（存量 `admin/123456` 不受影响）；`init_data.py` 在迁移中把默认管理员口令一次性升级为 ≥ 8 位（幂等）。

### 5.2 用例二：授权（RBAC 权限判断）

#### 5.2.1 两层授权模型

```
请求 → 第1层【权限码】该用户（经角色聚合）是否拥有 <module>:<action> 权限码？
         否 → 拒绝 40301
         是 → 第2层【对象归属】（只约束写操作）
            写（edit/delete/publish/test）：owner=创建者；非 owner 且非超管 → 40302
            读（list/详情/版本）：不检查归属，第1层通过即放行
            通过 → 放行
```

- **读放开、写收紧（方案 A，需求对齐确认）**：归属只约束写操作，防"误改/误删他人资源"；viewer 只读审计角色必须能浏览全平台资源。
- **超级管理员**（`users.is_superuser=true`）跳过业务模块两层检查；系统管理权限码 `system:*` 不做超管短路——仍受 system 接口自身 `system:*` 权限码约束（实时查库判定，避免双头无限权；`super_admin` 种子角色已含全部 `system:*`）。
- 权限码是"操作能力"判定，对象归属是"数据范围"判定；写操作两关都过才放行，读只过第 1 层。

#### 5.2.2 权限码体系

- 格式 `<module>:<action>`，**精确字符串匹配**（不支持通配符）；拥有某模块任一权限码即隐式拥有该模块 `list`。
- 权限码在 `permissions` 表维护，**新增可空字段 `module`**（VARCHAR(50)，用于权限页筛选/分组，不改变 code 存储方式）。
- seed 必须包含（`module` 字段同步写入）：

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
| assistant | `assistant:use`（§5.3 入口占位用） |

- **遗留种子码**（`agent:*`、`user:list` 等旧宽粒度码）保留在库中不删除（幂等共存），不再作为拦截依据；前端权限页展示但标注「遗留码」。

#### 5.2.3 对象归属规则（方案 A：读放开、写收紧）

| 规则 | 说明 |
|---|---|
| 资源表加字段 | `agents / models / prompts / knowledge_bases / tools` 的 `created_by` 为 `BIGINT NULL`（FK → users.id，`ON DELETE SET NULL`）；**NULL 视为"公共资源"** |
| owner 判定 | `resource.created_by == user.id` 或 `user.is_superuser` |
| 写操作收紧 | `create`：持权限码即可（新资源 `created_by` = 当前用户）；`edit/delete/publish/test`（作用于资源实例）：必须 owner 或超管，否则 `40302` |
| 读操作放开 | 列表/详情/版本/文档查看不做归属检查；列表不做数据范围裁剪 |
| 公共资源 | `created_by IS NULL` 的资源，持写权限码即可操作，不触发 40302 |
| 共享 | 本期不做，字段/表不预留（二期加 `resource_shares`） |

模块→权限码映射（写接口在权限码之外做归属校验；读接口仅权限码）：

| 模块 | 写接口 → 权限码 |
|---|---|
| agent | create→`agent:create`；update/start/stop→`agent:edit`；delete→`agent:delete`；publish/rollback→`agent:publish`；test→`agent:test` |
| model（含 provider） | create→`model:create`；update→`model:edit`（provider 连接测试 `/providers/{id}/test` 亦映射 `model:edit`，models 无实例 test 端点）；delete→`model:delete`（providers 无归属，models 有归属） |
| prompt | create→`prompt:create`；update→`prompt:edit`；delete→`prompt:delete`；publish/rollback→`prompt:publish` |
| knowledge | create→`knowledge:create`；update/config/上传/重试/分段编辑→`knowledge:edit`；delete/分段删除→`knowledge:delete`；retrieval-test→`knowledge:test` |
| tool | create→`tool:create`；update/enable/disable→`tool:edit`；delete→`tool:delete`；test→`tool:test` |
| conversation | export→`conversation:export`（其余读→`conversation:list`） |
| analytics | 全部→`analytics:view` |
| system | 写→对应 `system:*`（§5.2.5）；审计读→`system:audit:view` |

#### 5.2.4 内置角色与权限分配

初始化 4 个内置角色（**新增 `roles.is_system BOOLEAN NOT NULL DEFAULT false`**，4 个内置角色为 `true`），不可删除（删除守卫，规划错误码 `35002`）、可改权限：

| 角色 code | 名称 | 权限 |
|---|---|---|
| `super_admin` | 超级管理员 | 全部权限码 + 种子管理员 `is_superuser=true`（双重保险） |
| `admin` | 管理员 | 全部权限码（含 `system:*` 与 `assistant:use`） |
| `operator` | 运营 | 各业务模块 `list/create/edit/test` + `conversation:list` + `analytics:view` + `assistant:use`（不含 delete/publish/system） |
| `viewer` | 只读用户 | 各模块 `list` + `conversation:list` + `analytics:view`（不含 `assistant:use`） |

- 一个用户可挂多个角色，有效权限 = 各角色权限**并集**。
- 权限变更**实时生效**：服务端每次请求实时查库（不信任 JWT 内容）；JWT 中 `role_codes` 仅用于前端展示与菜单渲染。
- `GET /api/v1/users/me` 返回体扩展为 `{ user, roles[], permission_codes[] }`（超管返回 `["*"]`；无角色返回 `[]`）。

#### 5.2.5 服务端拦截设计

- 新增依赖工厂 `require_permission(code)`（放 `src/core/deps.py`）：校验当前用户（经角色聚合）是否拥有 code；缺码抛 `40301`。
- **系统管理接口补认证（强制项）**：现状 users/roles/permissions 路由（除 `/users/me` 外）匿名可写。V3 起：
  - 写接口挂 `Depends(get_current_user)` + `require_permission("system:user:manage" | "system:role:manage" | "system:permission:manage")`；
  - 读接口（`GET /users/search`、`GET /roles/`、`GET /permissions/`）只要求已登录；
  - `GET /audit-logs` 挂 `require_permission("system:audit:view")`。
- 业务模块路由按 §5.2.3 映射挂 `require_permission`；对象归属检查放 **Service 层**（仅写操作），API 层不重复判断；失败统一抛 `BizException`。
- **错误码约定**（HTTP 一律 200，业务码在 body）：
  - `40301` 无权限码（第 1 层拒绝）；`40302` 非资源 owner（第 2 层拒绝）；
  - 账号禁用不设新码，认证层返回现状 `401`「账号已被禁用」。

#### 5.2.6 前端权限落地（必须做）

- 登录后调 `GET /users/me`，将 `roles[] / permission_codes[]` 存入新建 `AuthContext`（React Context，不引入状态管理库）；提供 `hasPermission(code)`（含 `"*"` 通配；Mock 模式恒 true）。
- `DashboardLayout` 侧边栏菜单按权限过滤：业务菜单按对应模块 `list`，数据分析按 `analytics:view`，系统管理组按任一 `system:*`，助手气泡按 `assistant:use`；工作台仅需登录。
- 各模块页面创建/编辑/删除/发布/测试按钮按「权限码 + 对象归属（owner 或超管）」显隐；无权限进入路由展示 403 提示页。
- `apiClient` 补充业务 `code=401` 处理（清 token 跳登录，§5.1）。
- `/system/audit` 页从 Mock 切换到真实接口 `GET /audit-logs`（分页 + username/module/start/end 筛选）——**包含在本期工作量内**。

#### 5.2.7 审计（最小集）

- 新表 `audit_logs`：`id, user_id（可空，登录失败时为空）, username（冗余）, action, module, target_id, detail（JSON 文本）, ip_address, created_at`。
- **action 固定词汇**：`login_success / login_fail / create / update / delete`；**module 取** `auth / user / role / permission / agent / model / prompt / knowledge / tool / conversation`。
- 记录范围：登录成功/失败、系统管理模块（用户/角色/权限）全部写操作、业务资源 `delete`；不记录 list/读。
- 后端提供 `GET /api/v1/audit-logs`（鉴权见 §5.2.5；query 参数 `username / module / start / end` 均可选 + 分页）。

### 5.3 用例三：智能助手（占位，二期实现）

本期只做**形态定义与入口占位**，不实现对话能力：

1. **前端入口**：主布局右下角悬浮对话气泡（Shadcn UI）；点击展示「智能助手将在下一版本上线」占位面板 + 禁用态输入框。入口受独立权限码 `assistant:use` 控制（seed 中包含，默认不给 `viewer`）。
2. **预留接口**（本期 404 不注册，仅定契约）：

   ```
   POST /api/v1/assistant/sessions                  # 创建会话 → {session_id}
   POST /api/v1/assistant/sessions/{id}/messages    # 发消息（二期支持 SSE 流式）
   GET  /api/v1/assistant/sessions/{id}              # 会话详情与历史
   ```
3. **二期范围预告（非本期验收）**：多轮对话、基于平台内 Agent/知识库的路由问答、流式输出、对话记录落 `conversations` 表、token 计入用量统计。
4. 本条**不引入**任何后端代码；前端只加占位组件，不新建 service 文件。

---

## 6. 数据模型

### 6.1 存量表（V1，结构不变）

| 表名 | 模型类 | 关键字段 |
|---|---|---|
| `users` | `User` | username(VARCHAR 50 UK), email(VARCHAR 100 UK), hashed_password(VARCHAR 255), is_active, is_superuser, last_login |
| `roles` | `Role` | code(VARCHAR 100 UK), name, description(VARCHAR 200) |
| `permissions` | `Permission` | code(VARCHAR 100 UK), name, description(VARCHAR 200) |
| `user_roles` | 关联表 | user_id + role_id（复合主键，FK 均 ON DELETE CASCADE） |
| `role_permissions` | 关联表 | role_id + permission_id（复合主键，FK 均 ON DELETE CASCADE） |
| 业务表 | — | `agents / agent_versions / models / model_providers / prompts / prompt_versions / knowledge_bases / documents / segments / tools`（字段明细见 `docs/design/plans/` 各计划书 §4.3 与 ORM 源码） |

### 6.2 V3 数据模型变更汇总（迁移）

**现状核对**（迁移前必须确认）：`agents / prompts / knowledge_bases / tools` 四表**已有** `created_by VARCHAR(100)`（存创建者**用户名**）；`models` 表**没有** `created_by` 字段。因此本迁移不是单纯加列：

| 表 | 变更 |
|---|---|
| `agents` `prompts` `knowledge_bases` `tools` | `created_by` 由 `VARCHAR(100)` **原地改造为** `BIGINT NULL`（FK → users.id，`ON DELETE SET NULL`，INDEX） |
| `models` | 新增 `created_by BIGINT NULL`（FK → users.id，`ON DELETE SET NULL`） |
| `model_providers` | **不加** `created_by`，保持公共资源，仅受 `model:*` 权限码约束 |
| `roles` | 新增 `is_system BOOLEAN NOT NULL DEFAULT false` |
| `permissions` | 新增 `module VARCHAR(50) NULL` |
| `audit_logs` | 新表（§5.2.7） |
| 其余既有 RBAC 表 | 不变 |

**存量回填规则**（`created_by` 改造的一部分）
1. 迁移先把旧 `VARCHAR` 值回填：按 username 查 `users.id` 写入新 BIGINT 列；
2. 查不到对应用户的旧值 → 置 `NULL`（公共资源，存量资源可被权限码持有者操作）；
3. `init_data.py` 种子数据默认以 `admin` 用户名创建 → 回填后归属 `admin` 的 user_id；
4. 同一列原地改造，不另建列。

**显示形态**：各资源 Read schema 的 `created_by` 语义改为用户 id；新增可选字段 `created_by_name`（Service 层 JOIN users 取 username，查不到 NULL）供前端展示；权限判断一律用 id 字段。

**删除用户的归属处理**：`created_by` 外键 `ON DELETE SET NULL`——删除用户后其名下资源变公共资源（不阻塞删除）；`user_roles` 现状已级联清理。

**待建表**（与 §4.3 待建模块配套，字段明细见计划书）：`conversations / conversation_turns / turn_trace_steps / conversation_annotations`（对话日志）；工作台与统计模块不建独立表，直接聚合上述表。

**迁移方式**：`alembic revision --autogenerate -m "V3: RBAC 授权字段与审计表"` + `alembic upgrade head`；seed（全量权限码 + 4 内置角色 + `is_system=true` + 管理员绑定 `super_admin`）以独立迁移或 `init_data.py` 提供，**幂等可重跑**。

---

## 7. 接口规范与错误码

### 7.1 通用约定

- 所有路由挂 `/api/v1` 前缀；统一响应 `ResponseSchema { code, message, data }`；分页 `PageResult { items, total, page, page_size }`。
- 业务异常：`BizException(code, message)` → **HTTP 一律 200，业务码在 body**。
- 依赖注入链：`API ← Depends(get_xxx_service) ← Service ← Repository ← BaseRepository`。

### 7.2 错误码体系（全量汇总）

| 段 | 码 | 含义 | 出处 |
|---|---|---|---|
| 认证 | `10001` | 验证码不存在或已过期 | 存量 |
| 认证 | `10002` | 验证码错误 | 存量 |
| 认证 | `10004` | 用户已被禁用 | 存量（保留） |
| 认证 | `10005` | 用户名或密码错误 | **V3 新增**（合并"用户不存在/密码错误"） |
| 认证 | `401` | 未登录/token 失效/用户不存在/账号禁用 | 存量（业务码） |
| 系统管理 | `30001` | 用户不存在（user 模块）/ 权限码已存在（permission 模块），双模块共用码 | 存量 |
| 系统管理 | `30002` | 有部分角色不存在（user 模块分配角色路径） | 存量 |
| 系统管理 | `400` / `404` | 用户名或邮箱已存在 / 用户不存在（用户模块） | 存量 |
| 系统管理 | `35001` / `35002` | 角色不存在 / 内置角色不可删除 | **V3 规划**（角色模块现状无数字码，一并规范） |
| 授权 | `40301` | 无权限码（第 1 层） | **V3 新增** |
| 授权 | `40302` | 非资源 owner（第 2 层） | **V3 新增** |
| 模型 | `40001` / `40002` | 供应商名称已存在 / 供应商不存在 | 存量（40001 仅创建路径触发） |
| 模型 | `41001` / `41002` / `41003` | 模型标识已存在 / 供应商不存在 / 模型不存在 | 存量（41001/41002 仅创建路径触发） |
| Prompt | `42001` / `42002` | Prompt 不存在 / 版本不存在 | 存量 |
| 知识库 | `43001` | 知识库不存在 | 存量 |
| 知识库 | `43002` | 不支持的文件类型 / 文档不存在 | 存量 |
| 知识库 | `43003` | 分段不存在 | 存量 |
| 知识库 | `43011` | 只有失败的文档才能重试 | 存量 |
| 工具 | `44001` / `44002` | 工具名已存在 / 工具不存在 | 存量 |
| Agent | `45001` | Agent 不存在 | 存量 |
| Agent | `45002` | Agent 已在运行中（`status=active` 时 start） | 存量 |
| Agent | `45003` | Agent 已停止（`status=inactive` 时 stop） | 存量 |
| Agent | `45004` | 版本不存在（`rollback` 按 `version_id` 查） | 存量 |
| 对话日志 | `46001`~`46003` | 会话/轮次/导出格式类错误 | **V3 规划**（待建模块） |
| 数据统计 | `47001`~`47002` | 报表类型/导出格式错误 | **V3 规划**（待建模块） |

### 7.3 前端接口契约

- 前端 `apiClient` 自动解析响应 `data` 字段；待建模块（dashboard / conversation / analytics / audit-logs）的接口路径与方法以 `app/src/services/api/` 现有封装为准（详见 `docs/design/plans/README.md` §三 与各计划书 §2.2）。
- 回滚入参统一为 `version_id`（版本记录 ID；现状前端 agent/prompt 发送 `{version}`，列入前端改造点）。
- 对话 Trace 接口统一返回 `TurnTraceRead`（含 `steps`、`input_tokens`、`output_tokens`、`total_duration`、`model`）。

---

## 8. 开发规范（沿用 V1 §六）

**后端**：模块五件套（`api/service/repository/model/schema`）；ORM 继承 `BaseModel`（`id` + `created_at` + `updated_at`）；Repository 继承 `BaseRepository[T]`；Pydantic v2 类型化；`Depends` 注入；业务异常统一 `BizException`。

**前端**：页面 PascalCase 组件、服务/类型 camelCase；`@/` 路径别名；服务层 Mock/API 双实现模式（types → mock → api → 切换导出）；列表页支持搜索/筛选/分页，详情页支持编辑/删除确认。

**环境**：本地免 Docker（SQLite + fakeredis）；`start.bat` 一键启动；`init_data.py` 幂等演示数据（演示账号 `admin`）；`alembic upgrade head` 执行迁移。

---

## 9. 验收标准（用例级）

**认证（§5.1）**
- [ ] 错误验证码不能登录，且该 key 作废不可复用。
- [ ] 用户名不存在/密码错误均返回 `10005`「用户名或密码错误」（文案不可区分两者）；账号禁用仍返回 `10004`。
- [ ] 登录后 token 30 分钟内可用；`GET /users/me` 返回用户 + 角色 + 权限码。
- [ ] 禁用账号的存量 token 下一次请求即 401（「账号已被禁用」）。
- [ ] 登录成功/失败均可在 `audit_logs` 查到（用户名、结果、IP、时间）。
- [ ] 存量种子账号 `admin/123456` 在迁移重置口令前可正常登录；重置后按新口令（≥ 8 位）登录。

**授权（§5.2）**
- [ ] `viewer` 用户：所有写接口 `40301`；列表可见全部资源（含他人创建），详情可读，写操作 `40301`。
- [ ] `operator` 对他人创建的 Agent 执行 edit → `40302`；对自己的 Agent edit → 成功。
- [ ] 超管：任意资源可操作。
- [ ] 公共资源（`created_by IS NULL`）：有权限码即可操作，不触发 `40302`。
- [ ] 存量种子资源（回填后归属 admin）：viewer 列表可见（只读）；admin/超管可操作。
- [ ] 删除某用户后：其名下资源 `created_by` 变 NULL，用户删除不被资源阻塞。
- [ ] 匿名调用 `POST /users`、`PUT /roles/{id}/permissions` → 401（V3 补拦截验证）。
- [ ] 角色改权限后，该角色用户下一次请求即按新权限判定（无需重登）。
- [ ] 内置角色（`is_system=true`）删除被拒（`35002`）；遗留码保留可展示且不再参与拦截。
- [ ] 前端：`viewer` 登录后侧边栏不显示「创建 Agent」入口与删除按钮；系统管理菜单仅持有 `system:*` 者可见；助手气泡仅 `assistant:use` 持有者可见；业务 `code=401` 触发清 token 跳登录。

**审计（§5.2.7）**
- [ ] 登录成功/失败、用户删除、Agent 删除可查；`GET /audit-logs` 仅 `system:audit:view` 可访问。

**智能助手（§5.3）**
- [ ] 气泡与占位面板存在；无 `assistant:use` 的用户不显示气泡；3 个预留接口返回 404（未注册）；`services/` 无 assistant 服务文件。

**存量回归（§4）**
- [ ] 已实现接口行为不变（响应结构、分页、既有业务码）；前端 Mock 模式权限全放行、开发体验不变。

---

## 10. 约束与非功能

- 权限判断实时查库：单请求 ≤ 2 次查询（user→roles→permissions 一次 JOIN + 资源 owner 判断）；高频接口可选 Redis 缓存（key=`perm:{user_id}`，TTL 60s，不验收）。
- 所有新增接口走 `/api/v1` 前缀 + 既有依赖注入链。
- 前端沿用 Mock/API 双实现：权限相关 Mock 行为为「全放行」。
- 单行中文 commit 消息规范、禁止入库文件（`.env`、`chenguang.db`、`chenguang.db.bak_*`）等项目约定见 `CLAUDE.md`。

## 11. 开放项（不影响本期开发，记录待决）

1. 资源显式共享（B2）二期启动：owner + 共享对象并集的数据范围查询。
2. 智能助手二期：是否支持多 Agent 路由、是否复用 `conversations` 表结构。
3. 审计日志保留时长与归档策略（默认永久保留，待运维确认）。
4. token 30 分钟是否加 refresh 机制（当前无，登录即重新获取）。
5. 待建模块（工作台/对话日志/统计/审计查询）的实施顺序，以 `docs/design/plans/` 各计划书实施任务为准。

## 12. 变更记录（V1 → V2 → V3）

| 项 | V1 | V2 | V3 |
|---|---|---|---|
| 认证 | 已实现，散见于 §3.5 | 固化为规格 + 登录审计 + 统一 `10005` + 密码最小校验 | 并入 §5.1；补充前端业务 401 处理改造项 |
| 授权 | 无（系统接口匿名可写） | 权限码 + 对象归属两层模型，系统接口补认证 | 并入 §5.2；明确 `system:*` 不做超管短路、角色错误码规划段 35xxx（35001/35002，与计划书一致） |
| 数据模型 | 5 张 RBAC 表 | `created_by` 改造/新增 ×5、`roles.is_system`、`permissions.module`、`audit_logs` | 并入 §6；补充待建表（对话日志 4 张）与接口契约统一（`version_id`、`TurnTraceRead`） |
| 智能助手 | 无 | 占位（3 接口不注册） | 并入 §5.3 |
| 待建模块 | 待实现清单 | — | §4.3/§7.3：以计划书 + 前端契约为准 |
| 远程仓库 | gitee | GitHub（替换 origin） | 维持 GitHub |

## 13. 审查记录

> 按 `rongchuang-review-commit-push` 流程留痕：第 N 轮 AI 审核（发现与修订）/ 第 N 轮人工审查（用户结论）。

- [x] 第 1 轮 AI 审核：2026-12-18，结论「需修订后通过」。发现 6 项（高 1 / 中 3 / 低 2），已全部修订：
  - [高] §7.2 错误码表 `30001/30002` 归属错误 → 拆分三行：`30001`（用户不存在 + 权限码已存在，user/permission 双模块共用码）、`30002`（user 模块分配角色路径）、`35001`/`35002` 保留为规划码（角色模块现状无数字码，35xxx 规划段维持与计划书一致）
  - [中] §5.2.1 超管短路语义与 V2 口径对齐 → 改为「仍受 system 接口自身 `system:*` 权限码约束」表述
  - [中] §9 验收「admin/123456 仍可登录」与 §6.2 回填规则 3 冲突 → 改为「重置前可登录；重置后按新口令（≥8 位）登录」
  - [中] §4.3 模型管理行接口映射修正 → `/providers/{id}/test` 为唯一 test 端点（连接测试），`/models/:id/test` 标注为前端占位路由；§5.2.3 model 映射同步注明
  - [低] §2.2 「业务模块服务层已就绪」表述收窄 → 按模块列出对接真实接口与仍为 Mock 的范围
  - [低] §12 变更记录「35xxx」表述与 §7.2 修订保持同步
- [x] 第 1 轮人工审查：2026-12-18 用户结论「通过」（口径确认：前端业务码 401 按 V3「须补业务码 401 分支」执行，以代码现状为准；§11 开放项 5 条不影响本期开发）
