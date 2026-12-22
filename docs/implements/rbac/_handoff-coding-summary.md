# RBAC 授权功能 — 编码交付清单（供测试智能体）

> 生成时间：2026-12-22。数据库迁移版本 `e3f7a2b1c9d8`（head）。开发库：SQLite `chenguang.db`。

## 1. 变更文件
见 `git status`：38 个已跟踪文件被修改，新增 `alembic/versions/e3f7a2b1c9d8_v2_rbac授权与审计.py` 与 `src/modules/audit/{__init__,model,schema,repository,service,api}.py`。

核心改动：
- `src/core/deps.py`：新增 `require_permission(code)`、`_load_user_permission_codes`（Redis 缓存 60s）、`invalidate_user_perm_cache`、`invalidate_role_perm_cache`。
- `alembic/env.py`：`render_as_batch=True`；导入 audit model。
- `init_data.py`：45 权限码（33 新 + 12 legacy）、4 内置角色（is_system=1）、精确授权（super_admin 45 / admin 45 / operator 21 / viewer 7 = 118）、admin 超管 + super_admin 角色；幂等。
- `src/main.py`：挂载 audit 路由。

## 2. 逐 API 鉴权标注
标注格式：`鉴权=匿名|登录|<权限码>[+归属]`。所有业务异常 HTTP 200，看 body `code`。

### 认证 / 验证码
| 方法 | 路径 | 鉴权 | 备注 |
|---|---|---|---|
| GET | /api/v1/captcha | 匿名 | |
| POST | /api/v1/captcha | 匿名 | 校验验证码，失败即删 key |
| POST | /api/v1/auth/login | 匿名 | 10005 合并用户不存在/密码错；10004 禁用；写 audit login_success/login_fail |

### 用户 users
| 方法 | 路径 | 鉴权 |
|---|---|---|
| POST | /users | 登录 + system:user:manage；密码<8 → 30004 |
| GET | /users/search | 登录 |
| GET | /users/me | 登录（返回 UserMeRead{user,roles,permission_codes}，超管 ["*"]） |
| GET | /users/{id} | 登录 |
| GET | /users | 登录 |
| GET | /users/{id}/roles | 登录 |
| PUT | /users/{id}/roles | 登录 + system:user:manage |
| DELETE | /users/{id} | 登录 + system:user:manage |

### 角色 roles
| 方法 | 路径 | 鉴权 |
|---|---|---|
| GET | /roles/search | 登录 |
| POST | /roles | 登录 + system:role:manage（重码 35003） |
| GET | /roles/{id} | 登录 |
| GET | /roles/ | 登录 |
| PUT | /roles/{id} | 登录 + system:role:manage（不存在 35001） |
| DELETE | /roles/{id} | 登录 + system:role:manage（内置 35002） |
| PUT | /roles/{id}/permissions | 登录 + system:role:manage（无效权限 35004）；变更后该角色用户实时生效 |

### 权限 permissions
| 方法 | 路径 | 鉴权 |
|---|---|---|
| GET | /permissions/search | 登录 |
| GET | /permissions/{id} | 登录（不存在 30003） |
| GET | /permissions/ | 登录 |
| POST | /permissions | 登录 + system:permission:manage（重码 30001） |
| PUT | /permissions/{id} | 登录 + system:permission:manage |
| DELETE | /permissions/{id} | 登录 + system:permission:manage |

### 审计 audit
| 方法 | 路径 | 鉴权 |
|---|---|---|
| GET | /audit-logs | 登录 + system:audit:view；query: username/module/start/end/page/page_size |

### 供应商 providers（归 model 模块）
| 方法 | 路径 | 鉴权 |
|---|---|---|
| POST | /providers | 登录 + model:create |
| GET | /providers | 登录 + model:list |
| GET | /providers/{id} | 登录 + model:list |
| PUT | /providers/{id} | 登录 + model:edit |
| DELETE | /providers/{id} | 登录 + model:delete |
| POST | /providers/{id}/test | 登录 + model:edit |

### 模型 models
| 方法 | 路径 | 鉴权 |
|---|---|---|
| POST | /models | 登录 + model:create |
| GET | /models | 登录 + model:list |
| GET | /models/{id} | 登录 + model:list |
| PUT | /models/{id} | 登录 + model:edit + 归属 |
| DELETE | /models/{id} | 登录 + model:delete + 归属 |

### Prompt
| 方法 | 路径 | 鉴权 |
|---|---|---|
| POST | /prompts | 登录 + prompt:create |
| GET | /prompts | 登录 + prompt:list |
| GET | /prompts/{id} | 登录 + prompt:list |
| PUT | /prompts/{id} | 登录 + prompt:edit + 归属 |
| DELETE | /prompts/{id} | 登录 + prompt:delete + 归属 |
| POST | /prompts/{id}/publish | 登录 + prompt:publish + 归属 |
| GET | /prompts/{id}/versions | 登录 + prompt:list |
| POST | /prompts/{id}/rollback | 登录 + prompt:publish + 归属 |

### 知识库 knowledge
| 方法 | 路径 | 鉴权 |
|---|---|---|
| POST | /knowledge-bases | 登录 + knowledge:create |
| GET | /knowledge-bases | 登录 + knowledge:list |
| GET | /knowledge-bases/{id} | 登录 + knowledge:list |
| PUT | /knowledge-bases/{id} | 登录 + knowledge:edit + 归属 |
| DELETE | /knowledge-bases/{id} | 登录 + knowledge:delete + 归属 |
| 文档/分段 写 | /knowledge-bases/{id}/documents 等 | 登录 + knowledge:edit + 归属 |
| 检索测试 | /knowledge-bases/{id}/retrieval-test | 登录 + knowledge:test + 归属 |

### 工具 tools
| 方法 | 路径 | 鉴权 |
|---|---|---|
| POST | /tools | 登录 + tool:create |
| GET | /tools | 登录 + tool:list |
| GET | /tools/{id} | 登录 + tool:list |
| PUT | /tools/{id} | 登录 + tool:edit + 归属 |
| DELETE | /tools/{id} | 登录 + tool:delete + 归属 |
| enable/disable | /tools/{id}/enable|disable | 登录 + tool:edit + 归属 |
| POST | /tools/{id}/test | 登录 + tool:test + 归属 |

### Agent
| 方法 | 路径 | 鉴权 |
|---|---|---|
| POST | /agents | 登录 + agent:create |
| GET | /agents | 登录 + agent:list |
| GET | /agents/{id} | 登录 + agent:list |
| PUT | /agents/{id} | 登录 + agent:edit + 归属 |
| DELETE | /agents/{id} | 登录 + agent:delete + 归属 |
| start/stop | /agents/{id}/start|stop | 登录 + agent:edit + 归属（偏离：计划未单列，按资源实例写挂 edit） |
| POST | /agents/{id}/publish | 登录 + agent:publish + 归属 |
| GET | /agents/{id}/versions | 登录 + agent:list |
| POST | /agents/{id}/rollback | 登录 + agent:publish + 归属 |

## 3. 错误码
| code | 含义 |
|---|---|
| 401 | 未登录/token 失效/用户不存在/账号禁用 |
| 10001/10002 | 验证码不存在过期 / 验证码错误 |
| 10004 | 用户已被禁用（登录） |
| 10005 | 用户名或密码错误（登录，合并防枚举） |
| 40301 | 无权限（缺权限码） |
| 40302 | 无权限操作该资源（非 owner 写操作） |
| 30001 | 权限码已存在 |
| 30003 | 权限不存在 |
| 30004 | 密码长度不足 8 位 |
| 35001/35002/35003/35004 | 角色不存在 / 内置角色不可删除 / 角色已存在 / 无效权限ID |

## 4. 关键判定规则
- 超管（is_superuser）跳过业务权限码与归属；**system:* 码不做超管短路**（仍实时查库）。
- 隐式 list：拥有某模块任一 `<m>:*` 码即视为拥有 `<m>:list`。
- 公共资源 `created_by IS NULL`：有写权限码即可操作，不触发 40302。
- 读放开：list/详情/版本 不做归属裁剪，viewer 可见全部。
- 权限缓存 `perm:{user_id}` TTL 60s；用户角色变更、角色权限变更、用户删除时主动失效，下一次请求实时生效。

## 5. 已执行验证（主线程复核）
- `alembic upgrade head` 成功；5 张资源表 created_by 均为 BIGINT + FK SET NULL + 索引，数据保留并回填 admin(id=1)。
- `init_data.py` 连跑两次幂等；权限 45、授权 118、角色 4（is_system=1）。
- 冒烟全通过：匿名写 401；admin /users/me ["*"]；viewer 写 40301；viewer GET /agents 200；内置角色删除 35002；operator 改他人 agent 40302、改自己 200；/audit-logs 有记录；角色权限更新后 viewer 立即 40301；全部业务写接口 200。
- `pytest` 基线 7 通过 + 2 既有失败（test_file_uploader、test_jwt，与 RBAC 无关）。
