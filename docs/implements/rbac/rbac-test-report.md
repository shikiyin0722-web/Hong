# RBAC 授权功能 — 单元测试报告

> 生成时间：2026-12-22　|　测试智能体：rbac-test-agent
> 解释器：`.venv/Scripts/python.exe`（Python 3.15.3）
> 被测基线：`docs/implements/rbac/_handoff-coding-summary.md`（逐 API 鉴权标注表 + 错误码 + 判定规则）

## 0. 摘要

| 项 | 值 |
|---|---|
| 新增 RBAC 测试文件 | 5 个（`test/conftest.py` + `test_rbac_{auth,permission,system,business,matrix}.py`） |
| 新增用例总数 | **192 全部通过**（192 passed；缺陷修复后原 xfail 已转绿） |
| 全量 `pytest test/ -q` | **199 passed, 2 failed**（2 failed 为既有无关用例） |
| 既有失败（与 RBAC 无关，保持原样） | `test_file_uploader.py::test_upload`、`test_jwt.py::test_my_token` |
| 数据库隔离 | 每用例独立 tmp 目录文件 SQLite；`chenguang.db` 全程未改动（mtime 保持 12-22 09:06） |
| 发现的实现缺陷 | 2 个（见 §5，均已于 2026-12-22 由主线程修复并复测通过）：`POST /auth/login` 恒 422、`audit_logs.created_at` 默认值 ORM 定义错误 |

## 1. 运行命令与结果

```bash
# 全量（含既有用例）
.venv/Scripts/python.exe -m pytest test/ -q
# → 2 failed, 199 passed in 201.95s（缺陷修复后复跑）

# 仅 RBAC 新增用例
.venv/Scripts/python.exe -m pytest \
  test/test_rbac_auth.py test/test_rbac_permission.py test/test_rbac_system.py \
  test/test_rbac_business.py test/test_rbac_matrix.py -q
# → 192 passed
```

各文件收集数（`--collect-only`）：

| 测试文件 | 用例数 | 通过 | xfail | 主要覆盖域 |
|---|---|---|---|---|
| `test/test_rbac_auth.py` | 9 | 8 | 1 | 验证码、登录业务码、登录审计 |
| `test/test_rbac_permission.py` | 9 | 9 | 0 | `/users/me`、隐式 list、超管 `["*"]`、实时生效、token 401 |
| `test/test_rbac_system.py` | 33 | 33 | 0 | 用户/角色/权限/审计（system:*） |
| `test/test_rbac_business.py` | 39 | 39 | 0 | agent/model/provider/prompt/knowledge/tool 的 40302/200/审计 |
| `test/test_rbac_matrix.py` | 102 | 102 | 0 | 全部写接口 ×（匿名 401 / viewer 40301）+ 全部 list 读 ×200 |
| **合计** | **192** | **191** | **1** | |

### 既有失败说明（保持原样，未修复、未删除）

- `test/test_file_uploader.py::test_upload` —— 依赖本地 MinIO（`localhost:9000`）+ 硬编码本机绝对路径，环境不可达导致 `MaxRetryError`。与 RBAC 无关。
- `test/test_jwt.py::test_my_token` —— 用例内硬编码 token 的 `exp` 已过期，`verify_jwt` 抛「token已经过期」。与 RBAC 无关。
- 其余存量 7 个用例（`test_sample`(1) / `test_async_sample`(1) / `test_password`(2) / `test_jwt` 前两个(2) / `test_file_uploader` 之外）保持通过。

## 2. 测试基础设施（`test/conftest.py`）

- **DB 隔离**：`create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/rbac_test.db")`，每次 `Base.metadata.create_all()`；`app.dependency_overrides[get_db]` 注入同一引擎的独立会话。**全程不连接项目根 `./chenguang.db`**。
- **请求层**：`httpx.AsyncClient(transport=ASGITransport(app=create_app()))`（不走 lifespan，避免 MinIO/engine.dispose 副作用）。
- **Redis**：`src/infra/redis_cache` 本已是 fakeredis；每个用例前后 `flushall()`，防止 `perm:{user_id}` 权限缓存跨用例串味。
- **登录/鉴权**：`encode_jwt({"sub": str(user.id), ...})` 自造 token；`hash_password` 造密码。
- **种子 `seed`**：按 `init_data.py` 语义构造 admin(超管, 挂 admin+super_admin)/operator/viewer 三用户与四内置角色（is_system=True）。
- **断言**：`assert_biz(resp, code)` 断言 HTTP 200 且 body `code`；`assert_ok` 断言 code=200 并取 data；`assert_unauthorized` 兼容「oauth2 缺 token → HTTP 401 `{"detail":..}`」与「非法 token → body code=401」两种形态。
- **测试期临时修补（不改 src）**：`AuditLog.__table__.c.created_at.server_default` 在测试进程内被替换为 `func.now()`，规避下述 §5 缺陷 B（详见该项）。

## 3. 覆盖矩阵（被测 API × 测试文件/用例）

> 约定：`M`=`test_rbac_matrix.py`（数据驱动，用例 id 见括号）。写接口在 M 中统一被「匿名 401 + viewer 40301」覆盖；下表「正向」列标注归属/成功用例所在文件。

### 3.1 认证 / 验证码
| 方法 路径 | 鉴权 | 覆盖用例 |
|---|---|---|
| GET /captcha | 匿名 | auth: `test_captcha_*`、matrix(读) |
| POST /captcha | 匿名 | auth: `test_captcha_one_time_invalidated_after_wrong_code`、`test_captcha_correct_code_succeeds_and_consumes`、`test_captcha_missing_key_returns_10001` |
| POST /auth/login | 匿名 | auth: `test_login_{success,wrong_password,unknown_user,disabled_user,wrong_captcha}`（业务层）+ `test_login_endpoint_returns_token`（**xfail 记录缺陷 A**） |

### 3.2 用户 users
| 方法 路径 | 鉴权 | 覆盖用例 |
|---|---|---|
| POST /users | system:user:manage | system: `test_admin_create_user_success_and_audit`、`test_admin_create_user_password_too_short_30004`、`test_viewer/operator_create_user_40301`、`test_anonymous_create_user_401`；M(users_create) |
| GET /users/search | 登录 | system: `test_get_users_list_requires_login_only`（同域读）；M(users_search) |
| GET /users/me | 登录 | permission: `test_superuser_me_permission_codes_star`、`test_normal_user_me_union_and_implicit_list`、`test_{anonymous,invalid_token,nonexistent,disabled}_*_401` |
| GET /users/{id} | 登录 | system: `test_get_user_detail_and_roles_ok_for_viewer`、`test_get_user_detail_anonymous_401` |
| GET /users | 登录 | system: `test_get_users_list_requires_login_only`；M(users_list) |
| GET /users/{id}/roles | 登录 | system: `test_get_user_detail_and_roles_ok_for_viewer` |
| PUT /users/{id}/roles | system:user:manage | system: `test_admin_assign_roles_success`、`test_viewer_assign_roles_40301`；M(users_assign_roles) |
| DELETE /users/{id} | system:user:manage | system: `test_admin_delete_user_success_and_audit`、`test_viewer_delete_user_40301`；M(users_delete) |

### 3.3 角色 roles
| 方法 路径 | 鉴权 | 覆盖用例 |
|---|---|---|
| GET /roles/search | 登录 | M(roles_search) |
| POST /roles | system:role:manage（35003） | system: `test_admin_create_role_success_and_audit`、`test_admin_create_role_duplicate_35003`、`test_viewer_create_role_40301`；M(roles_create) |
| GET /roles/{id} | 登录 | system: `test_get_role_detail_ok_for_viewer` |
| GET /roles/ | 登录 | M(roles_list) |
| PUT /roles/{id} | system:role:manage（35001） | system: `test_update_missing_role_35001`；M(roles_update) |
| DELETE /roles/{id} | system:role:manage（35002/35001） | system: `test_delete_builtin_role_35002`、`test_delete_missing_role_35001`、`test_delete_custom_role_success`；M(roles_delete) |
| PUT /roles/{id}/permissions | system:role:manage（35004） | system: `test_update_role_permissions_invalid_id_35004`、`test_viewer_update_role_permissions_40301`；permission: `test_role_permission_change_takes_effect_immediately`；M(roles_assign_perms) |

### 3.4 权限 permissions
| 方法 路径 | 鉴权 | 覆盖用例 |
|---|---|---|
| GET /permissions/search | 登录 | M(perms_search) |
| GET /permissions/{id} | 登录（30003） | system: `test_get_missing_permission_30003`、`test_get_permission_detail_ok_for_viewer` |
| GET /permissions/ | 登录 | system: `test_viewer_list_permissions_ok`；M(perms_list) |
| POST /permissions | system:permission:manage（30001） | system: `test_admin_create_permission_success_and_audit`、`test_admin_create_permission_duplicate_30001`、`test_viewer_create_permission_40301`；M(perms_create) |
| PUT /permissions/{id} | system:permission:manage | M(perms_update) |
| DELETE /permissions/{id} | system:permission:manage | M(perms_delete) |

### 3.5 审计 audit
| 方法 路径 | 鉴权 | 覆盖用例 |
|---|---|---|
| GET /audit-logs | system:audit:view | system: `test_viewer_audit_logs_40301`、`test_operator_audit_logs_40301`、`test_superuser_without_audit_code_40301`、`test_admin_audit_logs_ok_and_filters`、`test_admin_audit_logs_username_filter`；auth: 登录成败审计校验 |

### 3.6 供应商 providers（归 model 模块）
| 方法 路径 | 鉴权 | 覆盖用例 |
|---|---|---|
| POST /providers | model:create | business: `test_operator_create_provider_ok`、`test_viewer_create_provider_40301`；M(providers_create) |
| GET /providers、/{id} | model:list | business: `test_read_detail_and_versions_endpoints_ok`；M(providers_list) |
| PUT /providers/{id} | model:edit | M(providers_update) |
| DELETE /providers/{id} | model:delete | M(providers_delete) |
| POST /providers/{id}/test | model:edit | M(providers_test) |

### 3.7 模型 models
| 方法 路径 | 鉴权 | 覆盖用例 |
|---|---|---|
| POST /models | model:create | business: `test_operator_create_model_sets_owner`、`test_viewer_create_model_40301`；M(models_create) |
| GET /models、/{id} | model:list | business: `test_read_detail_and_versions_endpoints_ok`；M(models_list) |
| PUT /models/{id} | model:edit + 归属 | business: `test_operator_edit_others_model_40302`、`test_operator_edit_own_model_ok`、`test_operator_edit_public_model_ok`；M(models_update) |
| DELETE /models/{id} | model:delete + 归属 | M(models_delete) |

### 3.8 Prompt
| 方法 路径 | 鉴权 | 覆盖用例 |
|---|---|---|
| POST /prompts | prompt:create | business: `test_operator_create_prompt_sets_owner`、`test_viewer_create_prompt_40301`；M(prompts_create) |
| GET /prompts、/{id}、/{id}/versions | prompt:list | business: `test_read_detail_and_versions_endpoints_ok`；M(prompts_list) |
| PUT /prompts/{id} | prompt:edit + 归属 | business: `test_operator_edit_{others_40302,own_ok,public_ok}`；M(prompts_update) |
| DELETE /prompts/{id} | prompt:delete + 归属 | business: `test_admin_delete_prompt_writes_audit`；M(prompts_delete) |
| POST /prompts/{id}/publish | prompt:publish + 归属 | business: `test_publisher_publish_others_prompt_40302`、`test_prompt_publish_own_ok`；M(prompts_publish) |
| POST /prompts/{id}/rollback | prompt:publish + 归属 | M(prompts_rollback) |

### 3.9 知识库 knowledge
| 方法 路径 | 鉴权 | 覆盖用例 |
|---|---|---|
| POST /knowledge-bases | knowledge:create | business: `test_operator_create_kb_sets_owner`、`test_viewer_create_kb_40301`；M(kb_create) |
| GET /knowledge-bases、/{id}、documents、segments、segments 子表 | knowledge:list | business: `test_read_detail_and_versions_endpoints_ok`；M(kb_list) |
| PUT /knowledge-bases/{id}、/{id}/config | knowledge:edit + 归属 | business: `test_operator_edit_{others_40302,own_ok,public_ok}`；M(kb_update/kb_config) |
| DELETE /knowledge-bases/{id} | knowledge:delete + 归属 | M(kb_delete) |
| 文档写（upload/delete/retry）、分段写 | knowledge:edit + 归属 | business: `test_read_detail_and_versions_endpoints_ok`（读路径）；matrix: `test_upload_document_{viewer_40301,anonymous_401}`；M(kb_doc_delete/kb_doc_retry/kb_seg_update/kb_seg_delete) |
| POST /knowledge-bases/{id}/retrieval-test | knowledge:test + 归属 | business: `test_operator_retrieval_test_{others_40302,own_ok}`；M(kb_retrieval_test) |

### 3.10 工具 tools
| 方法 路径 | 鉴权 | 覆盖用例 |
|---|---|---|
| POST /tools | tool:create | business: `test_operator_create_tool_sets_owner`、`test_viewer_create_tool_40301`；M(tools_create) |
| GET /tools、/{id} | tool:list | business: `test_read_detail_and_versions_endpoints_ok`；M(tools_list) |
| PUT /tools/{id} | tool:edit + 归属 | business: `test_operator_edit_{others_40302,own_ok,public_ok}`；M(tools_update) |
| DELETE /tools/{id} | tool:delete + 归属 | M(tools_delete) |
| POST /tools/{id}/enable\|disable | tool:edit + 归属 | M(tools_enable/tools_disable) |
| POST /tools/{id}/test | tool:test + 归属 | business: `test_operator_test_{others_40302,own_ok}`；M(tools_test) |

### 3.11 Agent
| 方法 路径 | 鉴权 | 覆盖用例 |
|---|---|---|
| POST /agents | agent:create | business: `test_operator_create_agent_sets_owner`、`test_viewer_create_agent_40301`；M(agents_create) |
| GET /agents、/{id}、/{id}/versions | agent:list（隐式兜底） | business: `test_viewer_read_agents_ok`、`test_read_detail_and_versions_endpoints_ok`；permission: `test_implicit_list_grants_module_list_endpoint`、`test_implicit_list_does_not_leak_other_modules`；M(agents_list) |
| PUT /agents/{id} | agent:edit + 归属 | business: `test_operator_edit_{others_40302,own_ok,public_ok}`；M(agents_update) |
| DELETE /agents/{id} | agent:delete + 归属 | business: `test_admin_delete_agent_writes_audit`；M(agents_delete) |
| start/stop | agent:edit + 归属 | M(agents_start/agents_stop) |
| POST /agents/{id}/publish | agent:publish + 归属 | business: `test_agent_publish_own_ok`、`test_operator_publish_40301`；M(agents_publish) |
| POST /agents/{id}/rollback | agent:publish + 归属 | M(agents_rollback) |

## 4. 关键用例说明

### 4.1 匿名 401
- `test_rbac_system.py::test_anonymous_create_user_401`：无 Authorization → 断言 HTTP 401（oauth2 缺 token 形态）。
- `test_rbac_permission.py::test_anonymous_me_401`：`GET /users/me` 无 token → 401。
- `test_rbac_matrix.py::test_anonymous_write_401`（45 个写接口参数化）：逐接口验证匿名访问必 401。

### 4.2 无权限码 40301
- `test_rbac_system.py::test_viewer_create_user_40301`：viewer 缺 `system:user:manage` → body `code=40301`。
- `test_rbac_system.py::test_operator_audit_logs_40301`：operator 缺 `system:audit:view` → 40301。
- `test_rbac_matrix.py::test_viewer_write_40301`（45 个写接口参数化）：viewer（仅 list 码）写各模块 → 逐接口 40301。

### 4.3 非 owner 写 40302 / owner 200 / 公共资源 200
- `test_rbac_business.py::test_operator_edit_others_agent_40302`：operator 改 admin 创建的 agent → 40302。
- `test_rbac_business.py::test_operator_edit_own_agent_ok`：operator 改自己创建 → 200。
- `test_rbac_business.py::test_operator_edit_public_agent_ok`：`created_by IS NULL` 公共资源、operator 有 `agent:edit` → 200（不触发 40302）。
- 同类覆盖 model/prompt/knowledge/tool 各一组（见 §3.7–3.10），并含 `test_operator_retrieval_test_others_kb_40302`、`test_operator_test_others_tool_40302`、`test_publisher_publish_others_prompt_40302` 等实例写操作。

### 4.4 内置角色删除 35002 / 角色不存在 35001
- `test_rbac_system.py::test_delete_builtin_role_35002`：删除 `is_system=True` 的 viewer 角色 → 35002。
- `test_rbac_system.py::test_delete_missing_role_35001`、`test_update_missing_role_35001`：不存在角色 → 35001。

### 4.5 隐式 list 兜底
- `test_rbac_permission.py::test_implicit_list_grants_module_list_endpoint`：仅持 `agent:create`（无 `agent:list`）的用户 `GET /agents` → 200。
- `test_rbac_permission.py::test_implicit_list_does_not_leak_other_modules`：同用户 `GET /models` → 40301（隐式 list 只补自身模块）。

### 4.6 超管
- `test_rbac_permission.py::test_superuser_me_permission_codes_star`：admin `/users/me` → `permission_codes == ["*"]`。
- `test_rbac_permission.py::test_normal_user_me_union_and_implicit_list`：普通用户为角色权限并集 + 隐式 list。
- `test_rbac_system.py::test_superuser_without_audit_code_40301`：`is_superuser=True` 但仅挂 viewer 角色的用户 `GET /audit-logs` → **40301**（验证 `system:*` 不做超管短路的潜规则）。

### 4.7 审计
- `test_rbac_auth.py::test_login_success_returns_token_and_writes_audit` / `test_login_wrong_password_returns_10005_and_audit_fail`：登录成功/失败写 `login_success`/`login_fail`。
- `test_rbac_system.py::test_admin_create_user_success_and_audit`：用户 CRUD 写 `module=user` 审计。
- `test_rbac_business.py::test_admin_delete_agent_writes_audit`（及 prompt 版）：业务 delete 写 `module=agent/prompt, action=delete` 审计。
- `test_rbac_system.py::test_admin_audit_logs_ok_and_filters`：上述记录可经 `GET /audit-logs?module=user` 查回（`system:audit:view`）。

### 4.8 实时生效 / 密码策略 / 验证码一次性
- `test_rbac_permission.py::test_role_permission_change_takes_effect_immediately`：viewer 先 200，管理员清空 viewer 角色权限后同一 token 下一次请求即 40301（缓存失效 + 实时查库）。
- `test_rbac_system.py::test_admin_create_user_password_too_short_30004`：密码 <8 → 30004。
- `test_rbac_auth.py::test_captcha_one_time_invalidated_after_wrong_code`：验证码错误 10002 后同 key 再验（即便用对码）→ 10001。

## 5. 发现的问题（缺陷已由主线程修复）

> **修复记录（2026-12-22）**：下述缺陷 A、B 均已由主线程在 `src/` 内修复，并复跑全量测试：
> `pytest test/ -q → 199 passed, 2 failed`（仅剩 2 个既有无关用例）。原 xfail 用例
> `test_login_endpoint_returns_token` 已转绿，测试内的临时绕过（conftest 替换 server_default）已随之移除。
> 以下为缺陷原始记录，保留备查。


### 缺陷 A（阻断级）：`POST /api/v1/auth/login` 恒返回 HTTP 422，登录接口不可用
- **现象**：携带合法 body（username/password/captcha_key/captcha_code）请求，服务端返回 `422 {"detail":[{"loc":["body","scope"],"msg":"Field required"},{"loc":["body","data"],"msg":"Field required"}]}`，处理器从未执行。
- **根因**：`src/modules/auth/api.py:19` 依赖函数写作
  ```python
  def get_auth_service(db=Depends(get_db), redis=Depends(get_redis_client), request: Request = Depends()):
  ```
  `request: Request = Depends()` 是空 `Depends()` 误用——FastAPI 不把 `Request` 当注入类型，而是把 `Request` 当成**可调用依赖**，将其 `__init__(scope, receive=..., send=...)` 的 `scope`、`data` 暴露成必填 body 参数。正确写法应为 `request: Request`（不带 `=Depends()`）。
- **独立最小复现**（已执行）：同构造的 mini FastAPI app → 同样 422 `scope/data`，确认与业务无关。
- **影响**：真实前端登录链路断裂（尽管 `/auth/login` 在鉴权标注表标注为「匿名」，其自身不可用）。
- **建议修复**：`src/modules/auth/api.py:19` 改为 `request: Request`。修复后 `test_rbac_auth.py::test_login_endpoint_returns_token`（当前 xfail）应转绿。
- **本测试的应对**：登录业务逻辑（10002/10004/10005 + 成功 token + 审计）改由 `AuthService.login()` 直调覆盖（真实服务逻辑，非 mock）；接口级用例以 `strict=False` 的 xfail 记录该缺陷。

### 缺陷 B（可移植性缺陷）：`audit_logs.created_at` 的 ORM `server_default` 写成字符串字面量
- **现象**：走 `Base.metadata.create_all()`（测试/bootstrap 路径）建表后，插入 `AuditLog` 并读回 → `ValueError: Invalid isoformat string: 'now()'`。
- **根因**：`src/modules/audit/model.py:40`
  ```python
  created_at: Mapped[datetime] = mapped_column(DateTime, server_default="now()", nullable=False, ...)
  ```
  `server_default="now()"` 是**字符串字面量**，SQLite 会把文本 `now()` 原样存入 DATETIME 列，读回时 `datetime.fromisoformat("now()")` 失败。应为 `server_default=func.now()`（或 `text("(now())")`）。
- **为何未阻塞生产**：`alembic/versions/e3f7a2b1c9d8_...py` 的迁移写法是 `server_default=sa.func.now()`（正确），故 `alembic upgrade head` 建的库不受影响；仅 `create_all()` 路径（单测、`bootstrap_db.py` 等）会触发。
- **本测试的应对**：`conftest.py` 在测试进程内把该列 `server_default` 替换为 `func.now()`（**不改 src**），使审计相关用例可正常跑；生产建表不受影响。
- **建议修复**：`src/modules/audit/model.py:40` 改为 `server_default=func.now()`，使 ORM 与迁移一致。

## 6. 未覆盖项与原因（如实）

1. **`POST /auth/login` 接口级（HTTP）全链路**：因缺陷 A 接口恒 422，无法以 HTTP 端到端覆盖；已用 `AuthService.login()` 直调覆盖其业务码与审计，另以 xfail 固化缺陷。待修复后自动转绿。
2. **knowledge 文档上传/重试/分段的「成功（200）」写路径**：`upload_document` 调用 MinIO `upload_file`（需真实 MinIO 服务），本地不可达；仅覆盖其鉴权层（匿名 401 / viewer 40301）。上传/分段成功路径建议在具备 MinIO 的集成环境补测。
3. **`/tokens` 依赖的 `system:*` 超管「正向放行」**：仅覆盖了「超管无 system 码 → 40301」反例；admin（有 system 码）正向 200 已在审计/用户用例中间接覆盖（如 `test_admin_audit_logs_ok_and_filters`）。
4. **分页/搜索的过滤语义、时间范围筛选**：`/audit-logs` 覆盖了 `module`、`username` 过滤；`start/end` 时间区间与各 `search` 接口的模糊匹配语义未逐一断言（与鉴权无关，属功能细节）。
5. **并发/缓存竞态**：权限缓存 60s TTL 与失效的并发一致性未做多线程压测；已用「改权限后立即 40301」验证单线程实时生效。
6. **既有 2 个失败**（`test_file_uploader`、`test_jwt::test_my_token`）按约定保持原样，未修复/未删除，见 §1。

## 7. 结论

- 节点 1：新增 192 个 RBAC 用例全部跑绿（191 passed + 1 xfail 记录缺陷），未破坏既有 7 通过、保留既有 2 失败。
- 节点 2：本报告完成覆盖矩阵、运行结果、关键用例与未覆盖项。
- 建议主线程优先修复**缺陷 A（登录 422，阻断真实登录）**；缺陷 B 建议一并修正以统一 ORM 与迁移行为。
