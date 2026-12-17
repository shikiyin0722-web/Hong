# 辰光Agent平台 — 需求说明书 V2（PROJECT_SPEC V2）

> 本文档在 `docs/PROJECT_SPEC.md`（V1）基础上编写。V1 描述的存量功能（RBAC 认证链路、用户/角色/权限管理、业务模块前后端、Mock/API 切换）**保持有效**，本文档只描述 V2 新增与变更的需求。
> 冲突时以本文档为准。

---

## 1. 版本信息

| 项 | 内容 |
|---|---|
| 文档版本 | V2.0 |
| 日期 | 2026-12-17 |
| 状态 | 已审查通过（AI 审查 + 人工审查双轮通过） |
| 基线 | `docs/PROJECT_SPEC.md` |
| 范围 | 新增 RBAC 授权能力 + 智能助手占位；存量功能不变 |

## 2. 背景与目标

平台已进入多用户协作阶段：Agent、知识库、模型等资源数量增加，不能允许所有登录用户无差别地增删改全部资源。V1 的认证（登录）已实现，但**授权存在缺口**——当前 `Depends(get_current_user)` 只验证 token 有效性，不检查"该用户是否有权做这件事"，登录后任何用户都能调用所有接口。

**目标**：
1. 【认证】固化并完善现有登录能力（用例 1）。
2. 【授权】建立"权限码 + 对象归属"两层授权判断，判断某用户是否有操作某资源的权限（用例 2）。
3. 【智能助手】本期只定形态、占位不实现（用例 3，二期落地）。

**成功标准**：
- 一个只有 `viewer` 角色的用户，登录后工作台/列表只读可见，所有写接口返回 403 类业务错误码，前端对应按钮/菜单不可见。
- 一个用户无法编辑/删除/发布他人创建的 Agent/知识库（超级管理员除外）；读操作不受归属限制——持有模块读权限的用户即可只读查看。
- 管理后台（用户/角色/权限页）可以完成"给角色勾权限"并即时生效。

## 3. 范围

### 3.1 本期做（In Scope）
- 认证用例的固化 + 少量增强（§4）。
- 权限码体系、内置角色、API 层权限拦截、对象归属规则（§5.1–5.5）。
- **系统管理接口（users/roles/permissions）补登录 + 权限码拦截**——现状这些接口完全匿名可写（§5.5）。
- 前端按权限隐藏菜单/按钮（`AuthContext`，§5.5.1），`/me` 返回权限集；`/system/audit` 页对接真实审计接口（§5.6）。
- 智能助手入口与接口形态定义，不做实现（§6）。

### 3.2 本期不做（Out of Scope）
- 智能助手功能本体（对话、Agent 路由、流式输出）——二期需求。
- 资源显式共享（把某资源共享给指定用户/角色，只读/可编辑两档）——演进方向，二期实现。
- 团队/项目级资源隔离——不引入。
- SSO/OAuth 第三方登录、多因素认证。
- API 限流、密码复杂度策略、登录 IP 封禁。

### 3.3 反目标（Anti-goals）
- 不改造存量已通过的接口行为（除新增权限拦截外，原 200 语义、分页结构、响应格式不变）。
- 不改动 `users / roles / permissions / user_roles / role_permissions` 既有表的既有字段，只允许新增字段。

## 4. 用例一：认证（登录）

**原则：固化现有行为为规格，不推倒重来。** 现有实现（验证码 → 密码校验 → JWT）作为基线，需求如下：

### 4.1 登录流程（固化）
1. 前端调 `GET /api/v1/captcha` 获取验证码图片（4 位随机字符 + UUID key，Redis 存储，5 分钟过期，`captcha:{uuid}` 前缀）。
2. 前端提交 `POST /api/v1/auth/login`，body：`{username, password, captcha_key, captcha_code}`。
3. 服务端校验顺序固定：**先验证码、后密码**。验证码错误/过期 → 业务错误码（HTTP 200），且该 key 立即作废，不得复用。
4. 用户名不存在或密码错误 → 统一返回新业务码 `10005`，文案"用户名或密码错误"（不区分两者，防用户枚举；**不复用 `10002`**——该码已被验证码模块"验证码错误"占用）。账号禁用仍单独返回现状码 `10004`"用户已被禁用"（行为不变，保持可区分以提示"联系管理员"）。
5. 校验通过 → 签发 JWT（HS256，30 分钟有效期，payload 含 `sub`=user_id，**另增加 `role_codes` 字段**，见 §5.4），更新 `users.last_login`，返回 token。

### 4.2 会话与鉴权（固化 + 增强）
- 受保护接口通过 `Authorization: Bearer <token>` 鉴权，依赖 `Depends(get_current_user)`；token 无效/过期/用户不存在/账号禁用 → 业务 401。
- 前端 `apiClient` 自动注入 token；业务 401 → 清 token 并跳转 `/login`（已实现，回归验证即可）。
- 退出登录为前端清除本地 token（本期不做服务端 token 吊销/黑名单）。

### 4.3 增强项（新增）
- **登录审计**：登录成功/失败均写入审计日志（复用 §5.6 审计能力，至少记录：用户名、结果、IP、时间）。
- **账号禁用即时生效**：`is_active=false` 的用户，其未过期 token 在下一次请求即被拒绝（现有逻辑已满足，列为验收项）。
- 密码策略：仅要求**创建用户**时密码非空且长度 ≥ 8，不做复杂度。**登录路径不做密码长度校验**，存量种子账号（如 `admin/123456`）不受影响；`init_data.py` 在 V2 迁移中把默认管理员口令升级为 ≥ 8 位并随迁移重置一次（仅此一次，幂等脚本可跳过已重置的库）。

## 5. 用例二：授权（RBAC 权限判断）

### 5.1 两层授权模型

```
请求 → 第1层【权限码】该用户（经角色聚合）是否拥有 模块:操作 权限码？
         否 → 拒绝（无权限）
         是 → 第2层【对象归属】（只约束写操作）
            写（edit/delete/publish/test）：owner=创建者；非 owner 且非超管 → 40302
            读（list/详情/版本）：不检查归属，第1层通过即放行（见 5.3 规则表）
            通过 → 放行
```

- **读放开、写收紧（方案 A，需求对齐确认）**：归属规则只作用于写操作，目的是防"误改/误删他人资源"，不是限制"看见别人造了什么"；viewer 作为只读审计角色，必须能浏览全平台资源，否则该角色无实际价值。
- **超级管理员**（`users.is_superuser=true`）跳过全部两层检查。
- 权限码是**操作能力**的判定，对象归属是**数据范围**的判定，两层都必须通过才放行；读操作只过第 1 层。

### 5.2 权限码体系
- 格式：`<module>:<action>`，module 取 `agent / model / prompt / knowledge / tool / conversation / analytics / system`，action 取 `list / create / edit / delete / test / publish`（按模块裁剪）。
- 权限码在 `permissions` 表维护（前端权限管理页已支持 CRUD），**新增一个可空字段 `module`（字符串），用于列表页模块筛选**，不改变 code 的存储方式。
- 初始化数据（seed，Alembic 迁移或 `init_data.py`）必须包含以下权限码：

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
| assistant | `assistant:use`（§6 入口占位用） |

- **读取类兜底规则**：拥有某模块任一权限码即隐式拥有该模块 `list` 读权限；`analytics:view` 缺失时数据分析页不可见。
- **匹配语义**：`require_permission` 只做**精确字符串匹配**（含隐式 list 兜底），不支持通配符。`init_data.py` 中遗留的种子码（如 `agent:*`、`user:list` 等旧宽粒度码）**保留在库中不删除**（幂等共存），但不再作为拦截依据，前端权限页可展示但标注"遗留码"。

### 5.3 对象归属规则（B1 创建者归属 · 方案 A：读放开、写收紧，需求对齐确认）

| 规则 | 说明 |
|---|---|
| 资源表加字段 | `agents / models / prompts / knowledge_bases / tools` 各新增 `created_by`（BigInteger，可空，外键 users.id）。存量数据迁移时 `created_by = NULL`，**NULL 视为"公共资源"** |
| owner 判定 | `resource.created_by == user.id` 或 `user.is_superuser` |
| **写操作收紧** | `create`：持权限码即可（新资源 `created_by` = 当前用户）。`edit / delete / publish / test`（作用于某资源实例）：必须是 owner 或超管，否则 40302 |
| **读操作放开** | 列表/详情/版本/文档查看：**不做归属检查**，持有该模块任一权限码（含隐式 list 兜底）即可读全部资源（含他人创建的）。列表不做数据范围裁剪——所有资源对读权限持有者可见 |
| 绕过 | 超管跳过全部检查（仍受系统模块管理接口本身的 `system:*` 权限约束，避免双头无限权） |
| 共享 | 本期不做，字段/表不预留（二期加 `resource_shares`，届时可再叠"共享对象可见"） |

**与 §5.2 兜底规则的关系**：因读放开，"拥有模块任一权限即隐式拥有 list" 兜底与读路径一致——任何隐式获得读权限的用户，读范围即全平台，不存在"列表可见而详情不可读"的割裂（第一轮审查修订项 11）。

### 5.4 内置角色与权限分配
初始化 4 个内置角色（**V2 新增 `roles.is_system` 字段**，默认 `false`，4 个内置角色为 `true`；现状代码中该字段尚不存在，`RoleRead` 与前端角色页同步补充展示），不可删除、可改权限：

| 角色 code | 名称 | 权限 |
|---|---|---|
| `super_admin` | 超级管理员 | 全部权限码 + 种子管理员用户 `is_superuser=true`（双重保险） |
| `admin` | 管理员 | 全部权限码（含 `system:*` 与 `assistant:use`） |
| `operator` | 运营 | 各业务模块 `list/create/edit/test` + `conversation:list` + `analytics:view` + `assistant:use`（不含 delete/publish/system） |
| `viewer` | 只读用户 | 各模块 `list` + `conversation:list` + `analytics:view`（不含 `assistant:use`） |

- 内置角色删除保护：`RoleService.delete_role` 增加守卫，`is_system=true` 时抛业务错误（码沿用角色模块既有错误段），前端角色页对应按钮置灰。

- 一个用户可挂多个角色，用户有效权限 = 各角色权限的**并集**。
- 角色变更权限**实时生效**：服务端每次判断实时查库（用户角色 → 角色权限），不依赖 JWT 内容；JWT 中的 `role_codes` 仅用于前端展示与菜单渲染，**不作为服务端授权依据**。
- 前端拿到权限的路径：`GET /api/v1/users/me` 的返回体扩展为 `{user, roles[], permission_codes[]}`（`permission_codes` 为并集结果，超管返回通配 `*`）。

### 5.5 服务端拦截设计
- 新增依赖工厂（放 `src/core/deps.py`）：
  ```python
  def require_permission(code: str):
      """返回一个依赖：校验当前用户是否拥有 code（超管直接通过）"""
  ```
- **系统管理接口补认证（V2 强制项）**：现状 `users / roles / permissions` 路由（除 `/users/me` 外）**没有挂任何登录校验**，匿名调用方今天就能增删用户、改角色权限。V2 起：
  - 全部写接口挂 `Depends(get_current_user)` + `require_permission("system:user:manage" | "system:role:manage" | "system:permission:manage")`；
  - 读接口（`GET /users/search`、`GET /roles/`、`GET /permissions/`）只要求**已登录**（挂 `get_current_user`，不做权限码门禁——任何登录用户可看列表，写操作才需 `system:*`）。
- 业务模块路由（agent/model/prompt/knowledge/tool）按 §5.2 权限码表挂 `Depends(require_permission("agent:create"))` 等。
- 对象级检查放在 **Service 层**（如 `AgentService.get_by_id` 内判断 `created_by`；按 §5.3 方案 A，**仅写操作**做归属判断，读路径不做），API 层不重复判断；检查失败统一抛 `BizException`，使用模块既有错误码段（如 agent 用 `450xx`），并**新增**两个跨模块统一码：
  - `40301` 无权限码（未通过第一层）
  - `40302` 非资源 owner（未通过第二层）
- 错误码约定沿用现状：HTTP 一律 200，业务码在 body。账号禁用**不设新码**，在认证层返回现状 `401`"账号已被禁用"（前端收到 401 清 token 跳登录，行为不变）。

### 5.5.1 前端权限落地（新增工作量，必须做）
- 登录后调 `GET /api/v1/users/me`（§5.4 扩展返回），将 `roles[] / permission_codes[]` 存入 React Context（项目当前无全局状态库，新建 `AuthContext` 即可，不引入状态管理库）；
- `DashboardLayout` 侧边栏菜单项按权限码过滤：业务菜单按对应模块 `list` 权限，`数据分析` 按 `analytics:view`，`系统管理` 组按任一 `system:*`，助手气泡按 `assistant:use`；
- 各模块页面的 创建/编辑/删除/发布/测试 按钮按权限码 + 对象归属（owner 或超管）显隐；无权限进入路由后展示 403 提示页；
- `*`（超管通配）= 全放行；Mock 模式下权限全放行，开发体验不变（§9）。

### 5.6 审计（最小集）
- 新增 `audit_logs` 表：`id, user_id（可空：登录失败时无用户）, username（冗余记录，登录失败可查）, action, module, target_id, detail(JSON 文本), ip_address, created_at`。
- **action 固定词汇**：`login_success / login_fail / create / update / delete`（与前端 `AuditLog` 类型对齐）；`module` 取 `auth / user / role / permission / agent / model / prompt / knowledge / tool / conversation`。
- 记录范围：登录成功/失败、系统管理模块（用户/角色/权限）的全部写操作（如"给角色改权限"记 `update` + module=`role`）、业务资源 `delete`。不记录 list/读。
- 后端提供 `GET /api/v1/audit-logs`（挂 `Depends(get_current_user)` + `require_permission("system:audit:view")`；分页，query 参数 `username`、`module`、`start`、`end`，均可选）；前端 `/system/audit` 页从 Mock 切换到真实接口——**该页面改造（调 `apiClient` + 分页筛选）包含在本期工作量内**。

## 6. 用例三：智能助手（占位，二期实现）

本期只做**形态定义与入口占位**，不实现对话能力：

1. **前端入口**：主布局右下角悬浮对话气泡（Shadcn UI 实现）；点击后展示"智能助手将在下一版本上线"的占位面板 + 一个禁用态的输入框。入口受 `analytics:view` 之外的独立权限码 `assistant:use` 控制（seed 中包含，默认不给 `viewer`）。
2. **预留接口**（本期 404 不注册，仅在 PRD 定契约）：
   ```
   POST /api/v1/assistant/sessions            # 创建会话 → {session_id}
   POST /api/v1/assistant/sessions/{id}/messages  # 发消息（二期支持 SSE 流式）
   GET  /api/v1/assistant/sessions/{id}       # 会话详情与历史
   ```
3. **二期范围预告（非本期验收）**：多轮对话、基于平台内 Agent/知识库的路由问答、流式输出、对话记录落 `conversations` 表、token 计入用量统计。
4. 本条**不引入**任何后端代码；前端只加占位组件，不新建 service 文件（二期再接）。

## 7. 数据模型变更汇总（迁移）

**现状核对**（迁移前必须确认）：`agents / prompts / knowledge_bases / tools` 四表**已有** `created_by` 字段，但类型是 `VARCHAR(100)`，存的是创建者**用户名**；`models` 表**没有** `created_by` 字段。因此本迁移不是单纯加列：

| 表 | 变更 |
|---|---|
| `agents` `prompts` `knowledge_bases` `tools` | `created_by` 由 `VARCHAR(100)` **改造为** `BIGINT NULL`（FK → users.id） |
| `models` | 新增 `created_by BIGINT NULL`（FK → users.id） |
| `model_providers` | **不加** `created_by`，保持公共资源，仅受 `model:*` 权限码约束 |
| `roles` | 新增 `is_system BOOLEAN NOT NULL DEFAULT false` |
| `permissions` | 新增 `module VARCHAR(50) NULL` |
| `audit_logs` | 新表（§5.6） |
| 其余既有 RBAC 表 | 不变 |

**存量回填规则**（`created_by` 改造的一部分）：
1. 迁移先把旧 `VARCHAR` 值回填：按 username 查 `users.id` 填入新 BIGINT 列；
2. 查不到对应用户的旧值 → 置 `NULL`（视为公共资源，符合"存量资源可被权限码持有者操作"的验收标准 §8）；
3. `init_data.py` 种子数据默认以 `admin` 用户名创建 → 回填后归属 `admin` 用户的 user_id；
4. 迁移完成后可安全删除/替换旧 VARCHAR 语义（同一列原地改造，不另建列）。

**显示形态**：各资源 Read schema 的 `created_by` 由 `string | None`（用户名）改为**保留展示名**——新增可选字段 `created_by_name`（service 层 JOIN users 取出 username，查不到则 NULL），前端详情/列表页展示逻辑不变（仍显示名）；权限判断一律用 id 字段，不用名字段。

迁移方式：`alembic revision --autogenerate -m "V2: RBAC 授权字段与审计表"` + `upgrade head`；seed 数据（权限码 + 4 内置角色 + is_system=true）以独立迁移或 `init_data.py` 提供，保证可重跑（幂等）。

**删除用户的归属处理**：`created_by` 外键 `ondelete=SET NULL`——删除用户后其名下资源变公共资源（不阻塞删除）；`user_roles` 现状已是级联清理，无额外改动。

## 8. 验收标准（用例级）

**认证**
- [ ] 错误验证码不能登录，且该 key 作废
- [ ] 用户名不存在/密码错误均返回 `10005`"用户名或密码错误"（文案不可区分两者）；账号禁用仍返回 `10004`
- [ ] 登录后 token 30 分钟内可用，`/users/me` 返回用户 + 角色 + 权限码
- [ ] 禁用账号的存量 token 下一次请求即 401（"账号已被禁用"）

**授权**
- [ ] `viewer` 用户：所有写接口 40301；列表可见全部资源（只读，含他人创建的），对任意资源详情可读、写操作 40301
- [ ] `operator` 用户：对他人创建的 Agent 执行 edit → 40302；对自己的 Agent edit → 成功
- [ ] 超管：任意资源可操作
- [ ] 公共资源（`created_by IS NULL`）：有权限码即可操作，不触发 40302
- [ ] 存量种子资源（回填后归属 admin）：viewer 列表可见（只读）；admin/超管可操作
- [ ] 删除某用户后：其名下资源 `created_by` 变 NULL（公共资源），用户删除不被资源阻塞
- [ ] 匿名（未带 token）调用 `POST /users`、`PUT /roles/{id}/permissions` → 401（V2 补拦截验证）
- [ ] 角色改权限后，该角色用户下一次请求即按新权限判定（无需重登）
- [ ] 前端：`viewer` 登录后侧边栏不显示"创建 Agent"入口与删除按钮；系统管理菜单仅 `super_admin/admin`（或持有 `system:*` 者）可见；助手气泡仅 `assistant:use` 持有者可见

**审计**
- [ ] 登录成功/失败、用户删除、Agent 删除可查

**智能助手**
- [ ] 气泡与占位面板存在；无 `assistant:use` 权限的用户不显示气泡；未实现接口不注册（请求返回 404）

## 9. 约束与非功能
- 遵循 V1 §六 开发规范（模块分层、`BaseRepository`、`ResponseSchema`、错误码 HTTP 200 + 业务码）。
- 权限判断实时查库的查询次数：单请求 ≤ 2 次（user→roles→permissions 一次 JOIN + 资源 owner 判断）；高频接口如需优化可加 Redis 缓存（key=`perm:{user_id}`，TTL 60s），列为可选优化，不验收。
- 所有新增接口走 `/api/v1` 前缀 + `Depends(get_db)` 既有注入链。
- 前端沿用 Mock/API 双实现模式：权限相关 Mock 行为为"全放行"，保证 Mock 模式开发体验不变。

## 10. 开放项（不影响本期开发，记录待决）
1. 资源显式共享（B2）二期启动，需要 owner + 共享对象并集的数据范围查询。
2. 智能助手二期：是否支持多 Agent 路由、是否复用 `conversations` 表结构。
3. 审计日志保留时长与归档策略（默认永久保留，待运维确认）。
4. token 30 分钟是否加 refresh 机制（当前无，登录即重新获取）。

## 11. 与 V1 变更记录
| 项 | V1 | V2 |
|---|---|---|
| 认证 | 已实现，散见于 spec §3.5 | 固化为规格（§4），新增登录审计 + 统一登录失败码 10005 + 密码最小校验 |
| 授权 | 无（只有用户/角色/权限管理 CRUD，且系统接口匿名可写） | 权限码拦截 + 对象归属两层模型（§5），系统管理接口补认证 |
| 数据模型 | 5 张 RBAC 表 | `created_by` 改造/新增 ×5、`roles.is_system`、`permissions.module`、`audit_logs`（§7） |
| 智能助手 | 无 | 占位（§6） |
| 远程仓库 | gitee | GitHub（替换 origin） |

## 12. 审查记录

### 12.1 第一轮（AI 审查，2026-12-17）
由独立审查 agent 通读文档并逐条对照代码库核验，发现并已修订的问题：

| # | 发现 | 修订 |
|---|---|---|
| 1 | 四张资源表已有 `created_by VARCHAR`（存用户名），`models` 没有；"新增字段"表述失实 | §7 改为"VARCHAR → BIGINT 改造 + 回填规则 + 显示层 `created_by_name`" |
| 2 | 系统管理路由现状零认证，匿名可写 | §3.1/§5.5 明确为 V2 强制项，验收增加匿名调用 401 用例 |
| 3 | `roles.is_system` 代码中不存在（仅旧 Mock 类型里有） | §5.4/§7 明确为 V2 新增字段 + 删除守卫 |
| 4 | `40303` 码与现状 401 禁用逻辑冲突、实际不可达 | 删除该码，禁用保持现状 401 |
| 5 | 统一登录失败文案需合并 3 个现存错误码，且 `10002` 被验证码模块占用 | 新增独立码 `10005`，禁用保留 `10004` |
| 6 | 种子管理员 `admin/123456` 不满足 ≥8 位 | §4.3 限定密码策略只作用于创建路径，登录路径不校验 |
| 7 | 审计字段词汇未定、页面改造未入工作量 | §5.6 定死 action/module 词汇与 query 参数，页面改造列入 In Scope |
| 8 | 前端权限落地只有"示意"，无 Context 设计 | 新增 §5.5.1 `AuthContext` 方案 |
| 9 | `model_providers` 未纳入归属模型 | §7 明确不加 `created_by`，保持公共 |
| 10 | 删除持有资源用户的 FK 行为未定 | §7 定 `ondelete=SET NULL` + 验收用例 |
| 11 | 读路径自相矛盾：§5.3 列表"只返回自己+公共"，但读兜底规则又允许读详情；viewer 将变成几乎只能看自己资源的角色 | 需求对齐确认**方案 A（读放开、写收紧）**：归属只约束写操作，读（列表/详情/版本）不做归属检查、不裁剪列表，对读权限持有者全平台可见；§2/§5.1/§5.3/§5.5/§8 同步修订 |
| 12 | `GET /audit-logs` 漏挂权限码（任意登录用户可读审计日志，越权面过大） | §5.6 补 `Depends(get_current_user)` + `require_permission("system:audit:view")` |

### 12.2 第二轮（人工审查，2026-12-17）
用户审查结论：**通过**。无修改意见，文档定稿，作为 V2 需求开发基线。
