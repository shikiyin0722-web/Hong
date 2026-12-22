# RBAC 授权模块 — 后端开发报告

> 交付物：`docs/implements/rbac/rbac-module-dev-report.md`
> 生成时间：2026-12-22　|　编写：rbac-document-agent
> 读者：能看懂 Python/FastAPI 的团队成员
> 事实来源：本文每一条接口、字段、错误码均已对照 `src/` 实际实现核对；设计依据为 `docs/design/plans/rbac-plan.md`。**计划书是设计依据、本报告是交付事实**，两者不一致处统一放入 §10「与计划书的偏离项及原因」，不掩盖差异。
> 关联材料：编码交付清单 `docs/implements/rbac/_handoff-coding-summary.md`、测试报告 `docs/implements/rbac/rbac-test-report.md`。

---

## 1. 模块范围与目标

本模块建立「权限码 + 对象归属」两层授权模型：服务端在 API 层拦截权限码、在 Service 层做对象归属校验，并以审计日志留痕。对应 `rbac-plan.md §5` 的任务号如下：

| 任务号 | 内容 | 本期状态 |
|---|---|---|
| Task 1 | 数据模型迁移（created_by 改造/新增、roles.is_system、permissions.module、audit_logs） | 已完成（`e3f7a2b1c9d8`） |
| Task 2 | 种子数据（权限码 + 4 内置角色 + is_system + 管理员绑定 super_admin） | 已完成（`init_data.py` 幂等） |
| Task 3 | `require_permission` 依赖工厂（并集 / 隐式 list / 超管短路 / 40301） | 已完成（`src/core/deps.py`） |
| Task 4 | 系统管理接口补认证（users/roles/permissions 写挂 `system:*`；`GET /audit-logs` 挂 `system:audit:view`） | 已完成 |
| Task 5 | 业务模块权限码拦截 + 归属校验（写 40302，读放开） | 已完成（agent/model/provider/prompt/knowledge/tool） |
| Task 6 | `/users/me` 扩展 + 内置角色删除守卫 + `RoleRead.is_system`/`PermissionRead.module` | 已完成 |
| Task 7 | 审计写入与查询（登录、系统管理写、业务 delete；`GET /audit-logs`） | 已完成 |
| Task 8 | **前端权限落地（AuthContext / 菜单按钮 / 403 页 / 审计页）** | **不在本期后端范围** |
| Task 9 | 回归验证 | 已完成（见 §9） |

**本期后端范围**：Task 1–7、Task 9 的后端部分。

**本期不做（明确边界）**：

- 前端 Task 8：`AuthContext`、菜单/按钮权限过滤、403 提示页、`/system/audit` 前端切换，均为前端任务，本报告不涉及。
- `conversation`（对话日志）、`analytics`（数据分析）、`assistant`（助手）三个领域的**后端接口**本期不实现；它们的权限码（`conversation:list`、`conversation:export`、`analytics:view`、`assistant:use`）已随种子写入库中，供前端菜单/入口显隐与将来后端接口使用。
- 资源显式共享、团队/项目级数据隔离（二期）。

---

## 2. 数据模型与迁移

迁移文件：`alembic/versions/e3f7a2b1c9d8_v2_rbac授权与审计.py`，`revision = "e3f7a2b1c9d8"`，`down_revision = "d858feccac09"`（当前 head）。`alembic/env.py` 已设 `render_as_batch=True` 并导入 `src.modules.audit.model`。

### 2.1 变更一览

| 对象 | 变更 | 实现要点 |
|---|---|---|
| `roles` | 新增 `is_system BOOLEAN NOT NULL DEFAULT 0` | batch 重建；`server_default=sa.text("0")`；内置角色为 `true`，不可删除 |
| `permissions` | 新增 `module VARCHAR(50) NULL`（带索引） | 模块分组用；遗留种子码 `module=NULL` |
| `audit_logs` | **新表**（追加写，仅 `created_at`，无 `updated_at`） | 见 §2.3 字段 |
| `agents` / `prompts` / `knowledge_bases` / `tools` | `created_by` 由 `VARCHAR(100)` **原地改造**为 `BIGINT NULL` + FK `users.id ON DELETE SET NULL` + 索引 | 先回填再 batch 重建 |
| `models` | **新增** `created_by BIGINT NULL` + FK SET NULL + 索引 | 存量 NULL（公共资源）。`model_providers` 不加 `created_by`，保持公共资源 |

### 2.2 SQLite 迁移的两个关键坑（照写，勿踩）

1. **改列类型必须用 `type_=`，不能用 `new_type=`**：SQLAlchemy 2.0 下 `batch_op.alter_column(..., new_type=...)` 的 `new_type` 不是该方法参数，会被 `**kw` 静默吞掉，导致迁移“跑成功但类型没改”。本项目写法为：
   ```python
   batch_op.alter_column(
       "created_by",
       type_=sa.BigInteger(),          # 正确：type_=（不是 new_type=）
       existing_type=sa.VARCHAR(length=100),
       existing_nullable=True,
       ...
   )
   ```
2. **SQLite 不能原地 ALTER 列类型，必须 `batch_alter_table(..., recreate="always")` 重建表**：`created_by` 改造、`models` 加外键、`roles`/`permissions` 加列均走 batch 重建；重建时数据自动拷贝。`models` 的索引在 batch 完成后（表名已换回）再 `op.create_index`。

### 2.3 `audit_logs` 字段（与 `src/modules/audit/model.py` 一致）

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| `id` | BIGINT / SQLite INTEGER | PK, autoincrement | 主键 |
| `user_id` | BIGINT | NULL, FK `users.id` ON DELETE SET NULL | 操作者；登录失败/未知用户为空 |
| `username` | VARCHAR(100) | NULL, 索引 | 冗余快照，用户删除后仍可追溯 |
| `action` | VARCHAR(50) | NOT NULL, 索引 | `login_success/login_fail/create/update/delete` |
| `module` | VARCHAR(50) | NOT NULL, 索引 | `auth/user/role/permission/agent/model/prompt/knowledge/tool` |
| `target_id` | BIGINT | NULL | 目标资源 ID |
| `detail` | TEXT | NULL | 详情（JSON 文本） |
| `ip_address` | VARCHAR(64) | NULL | 来源 IP |
| `created_at` | DATETIME | NOT NULL, 索引, `server_default=func.now()` | 记录时间 |

> 注：迁移中 `audit_logs.created_at` 用 `server_default=sa.func.now()`；ORM 模型 `AuditLog.created_at` 也已修正为 `server_default=func.now()`（测试期发现的原缺陷 B 已修复，见 §9）。

### 2.4 created_by 回填方式

迁移 `upgrade()` 对 agents/prompts/knowledge_bases/tools 四表先执行回填 SQL，再做列改造：

```sql
UPDATE {table} SET created_by = CAST(
  (SELECT u.id FROM users u WHERE u.username = {table}.created_by) AS INTEGER)
```

即：以旧值（用户名）匹配 `users.username` 取 `users.id`；**查不到对应用户 → 置 NULL（公共资源）**。种子演示数据默认以 `admin` 用户名创建，回填后归属 `admin(id=1)`。`models.created_by` 为新增列，存量一律 NULL。

---

## 3. 种子数据（`init_data.py`）

`init_data.py` 的 `seed_auth(db)` 按业务键判重，**幂等可重跑**（连跑两次结果一致）。

| 项 | 数量 | 实现核对 |
|---|---|---|
| 权限码合计 | **45** | `PERM_DEFS` 12 条 legacy（`module=NULL`）+ `NEW_PERM_DEFS` 33 条（带 `module`）。已用解释器核对：`len(PERM_DEFS)=12`、`len(NEW_PERM_DEFS)=33`、`len(_ALL_CODES)=45` |
| 内置角色 | **4** | `super_admin` / `admin` / `operator` / `viewer`，均 `is_system=True` |
| 授权总数 | **118** | `super_admin 45 + admin 45 + operator 21 + viewer 7 = 118`（`len(_ALL_CODES)*2 + len(_OPERATOR_PERMS) + len(_VIEWER_PERMS)` 核对为 118） |
| 管理员 | 1 | 用户名 `admin`，`is_superuser=True`，同时挂 `admin` + `super_admin` 两个角色（双重保险） |

**33 条新权限码按模块分布**：agent 6、model 4、prompt 5、knowledge 6（多一个 `knowledge:test`）、tool 5、conversation 2、analytics 1、system 4、assistant 1。

**角色权限集**：

| 角色 code | 权限集 | 条数 |
|---|---|---|
| `super_admin` | 全量 45（33 新 + 12 遗留） | 45 |
| `admin` | 全量 45 | 45 |
| `operator` | 各业务模块 `list/create/edit` + knowledge/tool `test` + `conversation:list` + `analytics:view` + `assistant:use`（**不含** delete/publish/system） | 21 |
| `viewer` | 各模块 `list` + `conversation:list` + `analytics:view`（**不含** `assistant:use`） | 7 |

**幂等行为（与代码逐条核对）**：

- 权限：已存在的 `code` 跳过；新码缺失则插入；旧库中已有新码但 `module` 为 NULL 时补 `module`。
- 角色：已存在则对齐 `is_system=True` 与 `description`；不存在则创建。
- 授权：按「期望集 - 现有集」补齐，并对「现有集 - 期望集」执行删除，**保证内置角色权限集与计划精确一致**（例如清理历史遗留的 operator→`user:list`/`role:list` 等多余授权）。
- 用户：`admin` 不存在则创建；`is_superuser=True` 幂等对齐；`admin`/`super_admin` 角色绑定幂等补齐。
- 实测：连跑两次后权限仍 45、角色 4、授权 118。

---

## 4. 接口清单

鉴权标注：`匿名` | `登录` | `<权限码>`；标 `+归属` 者为写操作还需通过对象归属校验（非 owner 写 → 40302）。业务异常均 HTTP 200、错误在 body `code`（认证层 401 除外）。路由挂载见 `src/main.py`（统一前缀 `/api/v1`）。

### 4.1 认证 / 验证码

| 方法 | 路径 | 鉴权 |
|---|---|---|
| GET | `/api/v1/captcha` | 匿名 |
| POST | `/api/v1/captcha` | 匿名（校验失败即删 key） |
| POST | `/api/v1/auth/login` | 匿名（10005 合并用户不存在/密码错；10004 禁用；写 login_success/login_fail 审计） |

### 4.2 用户 users

| 方法 | 路径 | 鉴权 |
|---|---|---|
| POST | `/users` | `system:user:manage`（密码 <8 → 30004） |
| GET | `/users/search` | 登录 |
| GET | `/users/me` | 登录（超管 `permission_codes=["*"]`；否则角色并集 + 隐式 list） |
| GET | `/users/{id}` | 登录 |
| GET | `/users` | 登录 |
| GET | `/users/{id}/roles` | 登录 |
| PUT | `/users/{id}/roles` | `system:user:manage` |
| DELETE | `/users/{id}` | `system:user:manage` |

### 4.3 角色 roles

| 方法 | 路径 | 鉴权 / 业务码 |
|---|---|---|
| GET | `/roles/search` | 登录 |
| POST | `/roles` | `system:role:manage`（重码 35003） |
| GET | `/roles/{id}` | 登录（不存在 35001） |
| GET | `/roles/` | 登录 |
| PUT | `/roles/{id}` | `system:role:manage`（不存在 35001） |
| DELETE | `/roles/{id}` | `system:role:manage`（内置 35002 / 不存在 35001） |
| PUT | `/roles/{id}/permissions` | `system:role:manage`（无效权限 35004；变更后该角色用户实时生效） |

### 4.4 权限 permissions

| 方法 | 路径 | 鉴权 / 业务码 |
|---|---|---|
| GET | `/permissions/search` | 登录 |
| GET | `/permissions/{id}` | 登录（不存在 30003） |
| GET | `/permissions/` | 登录 |
| POST | `/permissions` | `system:permission:manage`（重码 30001） |
| PUT | `/permissions/{id}` | `system:permission:manage` |
| DELETE | `/permissions/{id}` | `system:permission:manage` |

### 4.5 审计 audit

| 方法 | 路径 | 鉴权 / 查询参数 |
|---|---|---|
| GET | `/audit-logs` | `system:audit:view`；query：`username`/`module`/`start`/`end`/`page`/`page_size` |

### 4.6 业务模块（provider 归 model 模块）

| 方法 | 路径 | 鉴权 |
|---|---|---|
| POST | `/providers` | `model:create` |
| GET | `/providers`、`/providers/{id}` | `model:list` |
| PUT | `/providers/{id}` | `model:edit` |
| DELETE | `/providers/{id}` | `model:delete` |
| POST | `/providers/{id}/test` | `model:edit` |
| POST | `/models` | `model:create` |
| GET | `/models`、`/models/{id}` | `model:list` |
| PUT | `/models/{id}` | `model:edit` +归属 |
| DELETE | `/models/{id}` | `model:delete` +归属 |
| POST | `/prompts` | `prompt:create` |
| GET | `/prompts`、`/prompts/{id}`、`/prompts/{id}/versions` | `prompt:list` |
| PUT | `/prompts/{id}` | `prompt:edit` +归属 |
| DELETE | `/prompts/{id}` | `prompt:delete` +归属 |
| POST | `/prompts/{id}/publish`、`/prompts/{id}/rollback` | `prompt:publish` +归属 |
| POST | `/knowledge-bases` | `knowledge:create` |
| GET | `/knowledge-bases`、`/{id}`、`/{id}/documents`、`/{id}/documents/{doc_id}/segments`、`/{id}/segments` | `knowledge:list` |
| PUT | `/knowledge-bases/{id}`、`/{id}/config` | `knowledge:edit` +归属 |
| DELETE | `/knowledge-bases/{id}` | `knowledge:delete` +归属 |
| POST/DELETE | `/knowledge-bases/{id}/documents`、`/{id}/documents/{doc_id}`、`/{id}/documents/{doc_id}/retry` | `knowledge:edit` +归属 |
| PUT/DELETE | `/knowledge-bases/{id}/segments/{seg_id}` | `knowledge:edit` +归属 |
| POST | `/knowledge-bases/{id}/retrieval-test` | `knowledge:test` +归属 |
| POST | `/tools` | `tool:create` |
| GET | `/tools`、`/tools/{id}` | `tool:list` |
| PUT | `/tools/{id}` | `tool:edit` +归属 |
| DELETE | `/tools/{id}` | `tool:delete` +归属 |
| POST | `/tools/{id}/enable`、`/tools/{id}/disable` | `tool:edit` +归属 |
| POST | `/tools/{id}/test` | `tool:test` +归属 |
| POST | `/agents` | `agent:create` |
| GET | `/agents`、`/agents/{id}`、`/agents/{id}/versions` | `agent:list` |
| PUT | `/agents/{id}` | `agent:edit` +归属 |
| DELETE | `/agents/{id}` | `agent:delete` +归属 |
| POST | `/agents/{id}/start`、`/agents/{id}/stop` | `agent:edit` +归属 |
| POST | `/agents/{id}/publish`、`/agents/{id}/rollback` | `agent:publish` +归属 |

> 已逐个 `src/modules/*/api.py` 核对每个路由的 `Depends(...)`，与上表一致；`require_permission(...)` 集中在各 api 文件顶部以 `_xxx_yyy = require_permission("...")` 预构造。

---

## 5. 授权判定流程

### 5.1 两层模型

请求先过**第 1 层【权限码】**（聚合用户经角色得到的权限码），通过后再对**写操作**过**第 2 层【对象归属】**。读操作（list/详情/版本/文档/分段）只过第 1 层，不做归属裁剪。详情见 `src/core/deps.py` 的 `require_permission` 与各 service 的归属校验。

### 5.2 `require_permission(code)` 六步

对应 `src/core/deps.py::require_permission`：

1. 依赖 `get_current_user`：JWT 解析失败 / 用户不存在 / 账号禁用 → `BizException(code=401)`。
2. `is_system_code = code.startswith("system:")`；**非 `system:*` 且 `user.is_superuser` → 直接放行**（超管短路，不查库）。
3. 实时查库取并集：`user_roles → role_permissions → permissions`，单次 JOIN，`select distinct Permission.code`。
4. 隐式 list 兜底：遍历 `codes`，跳过 `system:*`，对每个码取首段 `module = c.split(":",1)[0]` 并加入 `f"{module}:list"`。
5. `code in allowed` 放行，否则 `BizException(code=40301, message="无权限")`。
6. 精确字符串匹配，**不支持通配符**（`*` 仅用于超管前端展示）。

### 5.3 隐式 list

拥有某模块**任一** `<m>:*` 权限码，即视为拥有 `<m>:list`。例：仅持 `agent:create` 的用户可 `GET /agents`（200）；但 `GET /models` 仍 40301（隐式 list 只补自身模块）。`GET /users/me` 也按同一口径拼接 `permission_codes`（`src/modules/user/api.py`）。

### 5.4 超管口径

`users.is_superuser=true` 短路全部**业务**权限码与归属校验；但 **`system:*` 码不做超管短路**，仍实时查库判定（超管若未挂含该 `system:*` 码的角色，`GET /audit-logs` 也会 40301）。种子 `super_admin`/`admin` 角色已含全部 `system:*`，日常使用不受影响。

### 5.5 权限缓存与失效

- 缓存键 `perm:{user_id}`，TTL **60s**（`PERM_CACHE_PREFIX="perm:"`、`PERM_CACHE_TTL=60`），值为排序后的权限码 JSON。底层为 `src/infra/redis_cache.py`（本地 fakeredis）。
- 主动失效时机：
  - `invalidate_user_perm_cache(user_id)`：用户分配角色（`UserService.assign_roles`）、删除用户（`UserService.delete_user`）后调用。
  - `invalidate_role_perm_cache(db, role_id)`：角色删除、角色改权限（`RoleService.delete_role` / `assign_permissions`）后调用，遍历该角色下所有用户逐个删缓存。
- 效果：角色改权限后，该角色用户**下一次请求**即按新权限判定，无需重登。

---

## 6. 对象归属校验

写操作的归属判定统一在各业务 Service 内实现（`ERR_FORBIDDEN_RESOURCE = 40302`），逻辑一致：

```
if resource.created_by is None:     放行   # 公共资源
elif current_user.is_superuser:     放行   # 超管
elif resource.created_by == user.id: 放行   # owner
else:  raise BizException(40302, "无权限操作该资源")
```

| 维度 | 行为 |
|---|---|
| 判定式 | `created_by == user.id or is_superuser`，`created_by IS NULL` 直接放行 |
| 作用范围 | 仅写操作：edit / delete / publish / rollback / test / start / stop / enable / disable / 文档写 / 分段写 / retrieval-test |
| 读操作 | 不做归属检查（list/详情/版本/文档/分段查看对所有登录用户开放） |
| 失败码 | `40302`「无权限操作该资源」 |
| 删除用户后 | 名下资源 `created_by` 由 FK `ON DELETE SET NULL` 置空（变公共资源），用户删除不被资源阻塞 |

已核对实现于 `agent/service.py`、`knowledge/service.py`、`model/service.py`、`prompt/service.py`、`tool/service.py`。

---

## 7. 审计

### 7.1 写入点（`AuditService.record(...)`，逐文件核对）

| 触发 | module | action | 说明 |
|---|---|---|---|
| 登录成功 | `auth` | `login_success` | `AuthService`，`user_id`=登录用户 |
| 登录失败 | `auth` | `login_fail` | 验证码错/用户不存在/密码错均记；`user_id=NULL`，`detail={username,reason}` |
| 用户创建 | `user` | `create` | detail `{username,email}` |
| 用户分配角色 | `user` | `update` | detail `{assign_roles:[...]}` |
| 用户删除 | `user` | `delete` | detail `{username}` |
| 角色创建/更新/删除 | `role` | `create/update/delete` | 分配权限也记 `update`，detail `{assign_permissions:[...]}` |
| 权限创建/更新/删除 | `permission` | `create/update/delete` | detail `{code,name[,module]}` |
| 业务资源删除 | `agent/model/prompt/knowledge/tool` | `delete` | detail `{name}`，`target_id`=资源 id |

> 业务资源的**读**不写审计；业务资源的 create/update 也**不**写审计（仅 delete 写，与计划 §2.8「记录业务资源 delete」一致）。

### 7.2 查询接口 `GET /api/v1/audit-logs`

- 鉴权：`require_permission("system:audit:view")`。
- 参数：`PageParams`（`page`/`page_size`/`keyword`）+ `username`（模糊 LIKE）/ `module`（精确）/ `start`、`end`（时间区间，含边界）。
- 排序：`id desc`（最新在前）；返回 `PageResult<AuditLogRead>`。

### 7.3 `AuditLogRead` 字段

`id, user_id, username, action, module, target_id, detail, ip_address, created_at`（`src/modules/audit/schema.py`，`from_attributes=True`）。

---

## 8. 错误码表

| code | 含义 | 触发层 |
|---|---|---|
| 401 | 未登录 / token 失效 / 用户不存在 / 账号禁用 | `get_current_user`（认证层，HTTP 200 + body，或缺 token 时 oauth2 直接 401） |
| 10001 | 验证码不存在或已过期 | `CaptchaService` |
| 10002 | 验证码错误 | `CaptchaService` |
| 10004 | 用户已被禁用（登录） | `AuthService.login` |
| 10005 | 用户名或密码错误（合并防枚举） | `AuthService.login` |
| 40301 | 无权限（缺权限码） | `require_permission` |
| 40302 | 无权限操作该资源（非 owner 写） | 业务 Service 归属校验 |
| 30001 | 权限码已存在（permissions 模块） | `PermissionService` |
| 30003 | 权限不存在 | `PermissionService.get/update/delete` |
| 30004 | 密码长度不足 8 位（创建用户） | `UserService.create_user` |
| 35001 | 角色不存在 | `RoleService` |
| 35002 | 内置角色不可删除 | `RoleService.delete_role` |
| 35003 | 角色已存在（code 重复） | `RoleService.create_role` |
| 35004 | 权限 ID 列表含无效 ID | `RoleService.assign_permissions` |
| 43012 | 对象存储(MinIO)未启用，暂无法上传文件 | `KnowledgeService.upload_document`（MinIO 可选，不可用时降级） |

> 备注：用户模块另沿用既有码 `400`（用户名/邮箱已存在）、`404`（用户不存在）、`30001/30002`（assign_roles 的用户/角色不存在）等，属存量沿革，不在本期新增错误码范围内。

---

## 9. 测试与验证

详见 `docs/implements/rbac/rbac-test-report.md`。要点：

- 新增 5 个 RBAC 测试文件（`test/conftest.py` + `test_rbac_{auth,permission,system,business,matrix}.py`），隔离到 `tmp_path` 独立 SQLite，全程不动 `chenguang.db`。
- 命令与结果：
  ```bash
  # 全量（含既有用例）
  .venv/Scripts/python.exe -m pytest test/ -q
  # → 2 failed, 199 passed

  # 仅 RBAC 新增用例
  .venv/Scripts/python.exe -m pytest \
    test/test_rbac_auth.py test/test_rbac_permission.py test/test_rbac_system.py \
    test/test_rbac_business.py test/test_rbac_matrix.py -q
  # → 192 passed
  ```
- 既有失败（与 RBAC 无关，保持原样）：`test/test_file_uploader.py::test_upload`（依赖本地 MinIO 不可达）、`test/test_jwt.py::test_my_token`（硬编码 token 已过期）。
- 覆盖矩阵：全部写接口 ×（匿名 401 / viewer 40301）+ 全部 list 读 200（`test_rbac_matrix.py` 数据驱动，45 个写接口逐条）；归属三类（他人 40302 / 自己 200 / 公共资源 200）；超管 `["*"]`；隐式 list；内置角色删除 35002；角色改权限实时生效；登录审计等。

**主线程冒烟关键结果**：

| 检查 | 结果 |
|---|---|
| 匿名写业务接口 | 401 |
| admin `/users/me` | `["*"]` |
| viewer 写 | 40301 |
| viewer `GET /agents` | 200（只读全可见） |
| 删除内置角色 | 35002 |
| operator 改他人 agent / 改自己 agent | 40302 / 200 |
| `/audit-logs` | 有记录，`system:audit:view` 生效 |
| 角色清空 viewer 权限后同 token 再请求 | 立即 40301（缓存失效 + 实时查库） |
| `alembic upgrade head` | 成功；5 张资源表 `created_by` 均 BIGINT + FK SET NULL + 索引，数据保留并回填 admin(id=1) |

**测试期间发现并已修复的 2 个缺陷**（由主线程修复并复测转绿）：

1. **缺陷 A：`POST /auth/login` 恒 422**。根因：`src/modules/auth/api.py` 中 `request: Request = Depends()` 误用（`Request` 被当成可调用依赖，暴露 `scope`/`data` 为必填 body）。修复为 `request: Request`（不带 `=Depends()`），已核对现文件正确。
2. **缺陷 B：`audit_logs.created_at` 的 ORM `server_default` 写成字符串 `"now()"`**，`create_all()` 路径读回报 `Invalid isoformat string: 'now()'`。修复为 `server_default=func.now()`（现 `src/modules/audit/model.py` 已一致），迁移侧本就用 `sa.func.now()`。

---

## 10. 与计划书的偏离项及原因

> 以下为「计划书设计」vs「代码现状」的实际差异，均以代码为准。

| # | 计划书 | 代码现状 | 原因 / 备注 |
|---|---|---|---|
| 1 | §4.3 Read schema 新增可选字段 `created_by_name`（service JOIN users 取 username） | `src/` 中**无** `created_by_name`（全仓 grep 无命中）；各 Read schema 仅有 `created_by: int \| None` | 本期只落了 `created_by` 的 BIGINT 语义，展示用 `created_by_name` 未实现。前端如需展示创建者名称，可后续由 service 补 JOIN。 |
| 2 | §2.6 映射 agent `test→agent:test` | 无 `POST /agents/{id}/test` 接口；`agent:test` 权限码已 seed 但**无对应路由** | agent 模块本期未提供 test 接口；agent 的实例写操作 start/stop 挂 `agent:edit`。`agent:test` 码保留供后续接口使用。 |
| 3 | §2.6 未单列 provider 的 `test_connection`/`/providers/{id}/test` | `POST /providers/{id}/test` 挂 `model:edit` | 供应商测试连接视为模型实例的写/测试类操作，归入 `model:edit`。 |
| 4 | §2.6 未明确 agent start/stop 的权限码 | `POST /agents/{id}/start`、`/stop` 挂 `agent:edit` + 归属 | 按「作用于资源实例的写操作挂 edit」的统一口径处理。 |
| 5 | §2.5 错误码为规划态（35001/35002），并提到角色/权限历史以无 code 的 `BizException` 抛错 | 已数字化落地：角色 35001/35002/35003/35004、权限 30001/30003、密码 30004（常量集中定义于各 service 顶部） | 按计划 Task 6「规范为数字码」执行。 |
| 6 | §4.3 说明 `models` 新增 `created_by` 且 Read schema 语义变更 | DB 有 `models.created_by BIGINT`；`ModelRead` 已暴露 `created_by: int \| None`（与 Agent/Prompt/KnowledgeBase/Tool 的 Read schema 一致），`_to_read` 填充 | 审查阶段发现 `ModelRead` 漏字段，已补齐；前端可读取 model 的 owner 用于按钮归属显隐。 |
| 7 | §2.3 admin 权限「全部权限码（含 system:* 与 assistant:use）」 | `admin` 与 `super_admin` 均使用 `_ALL_CODES`（45，含 12 条遗留码） | 相比计划文字多授予了 12 条遗留码，属「保留遗留码且内置角色全量持有」的实现选择，不影响拦截（遗留码不作为拦截依据）。 |

---

## 11. 已知限制与后续工作

1. **前端权限落地未做（Task 8）**：`AuthContext`、菜单/按钮过滤、403 提示页、`/system/audit` 前端切真实接口，均为前端任务，不在本期后端交付。
2. **Redis 缓存并发一致性**：`perm:{user_id}` TTL 60s + 主动失效在单线程下实测实时生效；但多实例/并发写场景下「失效 vs 回填」竞态未做压测与加锁，极端情况下可能出现短暂旧权限（≤60s）。
3. **knowledge 文档上传成功路径依赖 MinIO**：`upload_document` 调用 MinIO `upload_file`。本地未启动 MinIO 时，启动阶段仅打 WARNING（不再打 ERROR、不影响启动），上传接口返回业务码 `43012`（对象存储未启用）而非 500；上传/重试/分段的成功（200）路径需在具备 MinIO 的集成环境补测。启用方式：`docker compose -f docker/docker-compose.yaml up -d minio`。
4. **MySQL 未在本轮真实验证**：本轮仅在 SQLite 上跑通迁移与测试；迁移虽尽量写成兼容 MySQL 的 batch 形式，但 `BIGINT().with_variant(Integer,"sqlite")`、batch 重建等在 MySQL 8.4 上的实际行为未端到端验证。
5. **`created_by_name` 展示字段缺失**（见 §10 #1）：前端如需展示创建者用户名，需补 service JOIN。
6. **遗留码不作为拦截依据**：12 条 legacy 码（`user:list`、`agent:*` 等）保留在库中、内置角色持有，但 `require_permission` 的判定只看新码；如后续要彻底清理，需单独数据治理。

---

## 12. 审查记录

### 12.1 AI 审核

- 状态：通过（2026-12-22）
- 审查范围：code（38 改动 + audit 模块 + 迁移 + 种子）、测试（5 文件 192 用例）、本报告与测试报告。
- 核对方式：逐条比对报告陈述与 `src/` 实际代码；对 3 条关键偏离（`created_by_name` 缺失、agent 无 test 路由、`ModelRead` 无 created_by）全部用 grep/读源码复核，前两条属实、第三条确认为真实缺口。
- 发现与修订：`ModelRead` 缺 `created_by` → 已补 `created_by: int | None` 并在 `ModelService._to_read` 填充（冒烟 `GET /models/1` 返回 `created_by`）；本条 §10 #6 已同步更新。其余报告内容与代码一致，未见臆造。
- 验证：全量 `pytest test/ -q → 199 passed, 2 failed(既有无关)`；`alembic upgrade head` 通过；种子双跑幂等；主线程冒烟七项全通过。

### 12.2 人工审核

- 状态：待补录
- 说明：待人工评审后，在此填写评审人、评审日期、意见与结论。

---

> 本报告仅记录代码真实实现；凡与 `rbac-plan.md` 不一致处，已集中在 §10 说明并以 `src/` 代码为准。
