# 辰光 Agent 平台 — 模块计划书总览

> **基线**：`docs/prd/PROJECT_SPEC_V2.md`（V2 需求基线，冲突时以它为准）+ `docs/PROJECT_SPEC.md`（V1 存量基线）。
> **文档定位**：本目录为项目计划书，只写设计文档（架构设计 / UI 设计 / 数据库设计），**不包含任何实现代码**。

## 一、计划书清单（按模块独立成册，命名规范 `[模块名称]-plan.md`）

| # | 模块 | 计划书 | 后端落点 | 前端路由 | V2 权限码 |
|---|------|--------|----------|----------|-----------|
| 1 | 认证 | [auth-plan.md](auth-plan.md) | `src/modules/auth`、`src/modules/captcha` | `/login` | 登录接口匿名，其余登录即可 |
| 2 | 授权（RBAC） | [rbac-plan.md](rbac-plan.md) | `src/core/deps.py`（`require_permission`）+ 各模块 Service | 全局 `AuthContext` / 各级页面 | 全量权限码体系（见该计划书 §2.3） |
| 3 | 工作台 | [dashboard-plan.md](dashboard-plan.md) | `src/modules/dashboard`（聚合只读） | `/` | 登录即可（无独立权限码） |
| 4 | Agent 管理 | [agent-plan.md](agent-plan.md) | `src/modules/agent` | `/agents*` | `agent:list/create/edit/delete/test/publish` |
| 5 | 模型管理 | [model-plan.md](model-plan.md) | `src/modules/model`、`src/modules/provider` | `/models*` | `model:list/create/edit/delete` |
| 6 | Prompt 管理 | [prompt-plan.md](prompt-plan.md) | `src/modules/prompt` | `/prompts*` | `prompt:list/create/edit/delete/publish` |
| 7 | 知识库管理 | [knowledge-plan.md](knowledge-plan.md) | `src/modules/knowledge` | `/knowledge*` | `knowledge:list/create/edit/delete/test` |
| 8 | 工具管理 | [tool-plan.md](tool-plan.md) | `src/modules/tool` | `/tools*` | `tool:list/create/edit/delete/test` |
| 9 | 对话日志 | [conversation-plan.md](conversation-plan.md) | `src/modules/conversation`（待建） | `/conversations*` | `conversation:list/export` |
| 10 | 数据统计 | [analytics-plan.md](analytics-plan.md) | `src/modules/analytics`（待建） | `/analytics*` | `analytics:view` |
| 11 | 系统管理 | [system-plan.md](system-plan.md) | `src/modules/user`、`role`、`permission`、`audit` | `/system/*` | `system:user:manage`、`system:role:manage`、`system:permission:manage`、`system:audit:view` |
| 12 | 智能助手 | [assistant-plan.md](assistant-plan.md) | 本期不建（占位，接口仅定契约不注册） | 全站右下角悬浮气泡 | `assistant:use` |

## 二、总体架构（已确定，所有模块共用）

- **形态**：前后端分离，**非单体应用**。前端只通过 `/api/v1` 下的 REST JSON 接口访问后端。
- **前端**：React 生态，**仅 PC Web**（不做鸿蒙 / Android / iOS / 微信小程序）。
  - React 19 + TypeScript + Vite 7 + React Router v7 + Shadcn UI (Radix) + Tailwind CSS v4 + lucide-react。
  - 目录：`app/`。
- **后端**：Python 3.13 + FastAPI + SQLAlchemy 2.0（async）+ Pydantic v2 + Alembic。
  - 目录：`src/`，模块五件套 `api.py / service.py / repository.py / model.py / schema.py`，全部路由挂 `/api/v1` 前缀。
- **存储**：MySQL（生产）/ SQLite（本地开发 `chenguang.db`）；Redis（验证码，本地 fakeredis）；MinIO（知识库文档）。

## 三、通用设计约定（各计划书共用，正文不再重复展开）

### 1. 响应与错误
- 成功：`{ code: 200, message: "success", data: ... }`；业务错误 HTTP 一律 200，业务码在 body（`BizException(code, message)`）。
- 分页：`PageResult { items, total, page, page_size }`；分页参数 `PageParams(page, page_size, keyword)`。
- **V2 授权拒绝码**：`40301` 无权限码（第 1 层拒绝）；`40302` 非资源 owner（第 2 层拒绝）。

### 2. 认证（PRD V2 §4）
- JWT HS256，30 分钟有效，`Authorization: Bearer <token>`；payload 含 `sub`=user_id 与 `role_codes`。
- 受保护接口依赖 `get_current_user`；token 无效/过期/用户不存在/账号禁用 → 业务码 `401`（HTTP 200 + body code）。
- **V2 前端改造项**：现状 `app/src/services/api/client.ts` 仅在 HTTP 状态码 401 时清 token 跳转；业务码 `401` 走 HTTP 200 分支未被处理，V2 须在 `apiClient` 中识别业务 `code=401` → 清 token → 跳 `/login`。
- 登录失败统一业务码 `10005`「用户名或密码错误」；账号禁用保留 `10004`；验证码错误 `10002`、不存在/过期 `10001`。

### 3. 授权（PRD V2 §5，RBAC）
- 权限码格式 `<module>:<action>`，精确匹配（不支持通配）；拥有某模块任一权限码即隐式拥有该模块 `list`。
- 两层模型：① 权限码层 → 不通过 `40301`；② 对象归属层（**只约束写操作**）→ 不通过 `40302`。
- **方案 A（读放开、写收紧）**：读（列表/详情/版本）不做归属检查；写（edit/delete/publish/test 等作用于资源实例的操作）须 `owner` 或超管。
- 资源表统一新增/改造 `created_by BIGINT NULL`（FK → `users.id`，`ON DELETE SET NULL`；NULL = 公共资源，任何持写权限码者可操作）。
- 内置角色 4 个（`super_admin / admin / operator / viewer`），`roles.is_system=true` 不可删除；用户有效权限 = 多角色权限并集，实时查库，JWT 的 `role_codes` 仅供前端展示。
- `GET /api/v1/users/me` 扩展返回 `{ user, roles[], permission_codes[] }`，超管 `permission_codes` 返回 `["*"]`。

### 4. 审计（PRD V2 §5.6）
- 表 `audit_logs`；`action` 固定词汇 `login_success / login_fail / create / update / delete`；`module` 取 `auth / user / role / permission / agent / model / prompt / knowledge / tool / conversation`。
- 记录范围：登录成功/失败、系统管理模块全部写操作、业务资源 delete。

### 5. 前端
- 服务层 Mock/API 双实现：`app/src/services/<module>.ts` 按 `VITE_USE_MOCK` 切换 `mock/*` 与 `api/*`。
- 权限：登录后 `AuthContext` 持有 `permission_codes[]`；菜单/按钮按权限过滤；无权限路由显示 403 提示页；Mock 模式权限全放行（`*`）。

### 6. 每份计划书的固定结构
1. 模块概述　2. 架构设计（后端 / 前端 / 接口清单 / 权限）　3. UI 设计（页面设计、静态原型、线框、交互）　4. 数据库设计（4.1 概念模型-类图、4.2 物理模型-ER 模型、4.3 表结构说明、4.4 V2 迁移）　5. 实施任务　6. 验收标准

### 7. 图表约定
- 概念模型用 Mermaid `classDiagram`（类图）；物理模型用 Mermaid `erDiagram`（ER 模型）。
- ER 图中的属性类型为逻辑类型（`bigint / varchar / text / datetime / boolean / int / decimal / json`），精确长度与约束见同章「表结构说明」。
- UI 静态原型位于 `docs/ui/v1_dashboard.html` ~ `v9_system.html`（纯 HTML + CSS + JavaScript，可浏览器直接打开）；设计规范见 `docs/design/ui/ChenguangAgentDesign.md`。

## 四、审查记录

### 第 1 轮 AI 审核（2026-12-17，AI-Review-Agent）

- **结论**：有条件通过 → 以下问题已全部修订，修订后通过。
- **已核验一致**：权限码清单与 4 内置角色、40301/40302 两层授权（方案 A）、审计 action/module 词汇、`created_by` 迁移（4 表改造 + models 新增、model_providers 不加）、各模块既有错误码、前端路由与待建模块接口路径、全部计划书均含架构/UI/数据库设计（类图 + ER 图）且无实现代码、智能助手占位范围。
- **发现与修订**：
  - **H1** Agent 状态枚举/默认值错误：`running/stopped` → 实际 ORM 枚举 `active/inactive/error/draft`（默认 `draft`）；同步修订 agent-plan（状态机、45002/45003 触发、ER、表结构）与 dashboard-plan（`active_agents = status='active'`）。
  - **H2** 前端业务 401 处理：`client.ts` 现状仅处理 HTTP 401，业务码 `401`（HTTP 200）未处理 → README、auth-plan、rbac-plan 明确列为 V2 前端改造项与验收项。
  - **M1** rollback 入参：后端 `RollbackRequest` 为 `version_id: int`，前端现发 `{version}` → agent-plan / prompt-plan 统一契约为 `version_id` 并列为前端 service 改造点；42002/45004 描述同步更正。
  - **M2** conversation Trace 响应：前端 `getTraceSteps` 现返回 `TraceStep[]` → 统一为 `TurnTraceRead`（对应 `TurnTrace`）并列为改造点；补 `timestamp ← created_at` 映射。
  - **M3** 知识库枚举：文档状态 `pending/processing/completed/failed`、知识库状态 `ready/indexing/error/empty`（默认 `empty`）、重试置回 `pending` → knowledge-plan 更正。
  - **M4** 设计规范色值/圆角：`#2563EB`/8px → 主色 `#2C3E50`、强调 `#EFA47F`、辅助 `#1ABC9C`、卡片圆角 4px → rbac-plan、assistant-plan 更正。
  - **M5** 超管口径：与 PRD §5.3 对齐——业务权限码/归属校验超管短路；`system:*` 系统管理权限码不做超管短路、仍需实时查库判定 → rbac-plan §2.1 修订。
  - **M6** 模型/供应商默认值与枚举：provider `status` 默认 `disconnected`（`connected/disconnected/error`）、类型 `openai/anthropic/aliyun/azure/local/custom`；model 默认 `available`、币种 `USD`；40001/41001/41002 仅创建路径触发 → model-plan 更正。
  - **M7** system-plan 表结构说明：roles/permissions `description` 更正为 `VARCHAR(200)` 并清理残留表述。
  - **M8** 工具默认值与类型：`status` 默认 `disabled`（`enabled/disabled/error`）、类型 `builtin/http_api/custom_function` → tool-plan 更正。
  - **L1–L5** 字段级细节与措辞：agent/prompt `version` 默认 `v0.1`；`success_rate` 为 `NUMERIC(5,2)`（agent/tool）；prompt/knowledge `description` 为 `VARCHAR(500)`；knowledge 各配置默认值、`minio_path VARCHAR(1000)`；model_providers.name 无 DB UNIQUE（service 查重）；列表筛选参数标注「V2 扩展」；角色模块错误码规范为规划码 `35001/35002` 并补充 system-plan 既有错误码表；`AuthGuard.tsx` 路径、dashboard ER 属性类型、audit_logs 可空关系标识、rbac-plan 内联 SQL 改文字规则、assistant 基线章节号等统一修正。
- **人工审查轨**：待用户确认（见 My-Review-Agent 用户审核单）。

### 第 1 轮人工审查（2026-12-17，My-Review-Agent 用户审核单）

- **状态**：用户已审核并确认通过（2026-12-17，回复「通过」）。
- **确认事项**：12 模块拆分与命名；待建模块按前端现有接口契约落地；规划错误码段 46xxx/47xxx/35xxx；只引用现有原型 + 线框图；analytics 简化与 `model_providers` 无 `created_by`；system 下存量 Mock 页本期不改造；智能助手占位范围。
- **遗留**：commit 消息由用户指定后进入本地提交与推送。
