# 辰光 Agent 平台 · 数据库设计报告

- 版本：V3（与 `docs/prd/PROJECT_SPEC_V3.md` §6 对齐）
- 日期：2026-12-18
- 输入：`PROJECT_SPEC_V3.md`、`docs/design/plans/**/*.md`（各模块 §4 数据库设计）、`init_data.py`（演示数据同源）、ORM 源码（`src/core/base_model.py`、`src/modules/*/model.py`）
- 交付物（本目录）：

| 文件 | 说明 |
|---|---|
| `script.sql` | 建库建表 DDL（MySQL 8），含 20 张表、外键、索引、注释 |
| `init_data.sql` | 幂等初始化数据（RBAC 种子 + 业务演示数据） |
| `database-design-report.md` | 本报告 |
| `er-conceptual-*.html` / `.png` | 概念设计模型（ER Diagram，5 域） |
| `er-physical-*.html` / `.png` | 物理设计模型（Database Schema，5 域） |

---

## 1. 选型与总体架构

| 层 | 选型 | 说明 |
|---|---|---|
| 关系型数据库 | **MySQL 8.x**（生产） | InnoDB、`utf8mb4/utf8mb4_unicode_ci`；支持外键、JSON 原生类型 |
| 关系型数据库（开发） | SQLite（`chenguang.db`） | 经 SQLAlchemy ORM + Alembic 自动生成 schema，差异见 §6.4 |
| NoSQL / 缓存 | **Redis** | 登录验证码（必需）；权限缓存（可选扩展）；本地开发用 fakeredis |
| 对象存储 | MinIO | 知识库文档文件（`documents.minio_path`），文件本体不落关系库 |

**数据流分层**：RBAC/审计域（系统管理）+ 资源域（模型/Agent/Prompt/知识库/工具）+ 日志域（对话/轮次/Trace/标注）。工作台与数据分析**只读聚合**日志域，不建独立统计表（analytics-plan §4：本期无新表）。

## 2. 概念设计模型（ER 概览）

概念模型共 5 个域、18 个实体（不含 2 张关联表 `user_roles`、`role_permissions`；合计 20 张表）：

1. **认证与 RBAC 域**：用户、角色、权限、审计日志。
   关系：用户 N↔N 角色、角色 N↔N 权限（经关联表）；审计日志 1←N 用户（`user_id` 可空，登录失败时置空；`username` 冗余快照）。
2. **模型域**：供应商 1↔N 模型；模型 1↔N Agent（`model_id` 可空）。
3. **Prompt 域**：Prompt 1↔N Prompt 版本（当前版 `is_current`）。
4. **知识库域**：知识库 1↔N 文档 1↔N 分段（分段冗余 `knowledge_base_id` 便于直接按库检索）。
5. **对话日志域**：会话 1↔N 轮次 1↔N Trace 步骤；会话 1↔1 标注；会话 N←1 Agent / N←1 用户（均可空，删除置空保日志）。
   **工具**：独立实体，经 Agent `config`（JSON）绑定调用，无直接外键。

各域详细 ER 图见 `er-conceptual-*.png`（本目录）。

## 3. 物理设计：表结构（20 张）

统一约定（BaseModel）：业务表均有 `id BIGINT AUTO_INCREMENT` 主键、`created_at DATETIME`、`updated_at DATETIME`；`audit_logs` 为追加日志表，无 `updated_at`。

### 3.1 RBAC 核心 + 审计（6 张）

| 表 | 要点 |
|---|---|
| `users` | `username`(50) UK、`email`(100) UK、`hashed_password`(255, bcrypt)、`is_active`、`is_superuser`、`last_login` |
| `roles` | `code`(100) UK、`name`、`description`(200)；**V3 新增 `is_system` TINYINT(1) NOT NULL DEFAULT 0**（内置角色不可删，错误码 35002） |
| `permissions` | `code`(100) UK、`name`、`description`(200)；**V3 新增 `module` VARCHAR(50) NULL**（权限页分组筛选；遗留码为 NULL） |
| `user_roles` | 复合主键 `(user_id, role_id)`，FK 均 ON DELETE CASCADE |
| `role_permissions` | 复合主键 `(role_id, permission_id)`，FK 均 ON DELETE CASCADE |
| `audit_logs`（V3 新表） | `user_id`（可空，SET NULL）、`username`（VARCHAR(100) NULL 冗余快照）、`action`（login_success/login_fail/create/update/delete）、`module`（auth/user/role/permission/agent/model/prompt/knowledge/tool/conversation）、`target_id`（可空）、`detail`（TEXT/JSON）、`ip_address`（VARCHAR(64)）；索引 `user_id`、`username`、`module`、`action`、`created_at` |

### 3.2 模型域（4 张）

| 表 | 要点 |
|---|---|
| `model_providers` | `name`、`type`（openai/anthropic/aliyun/azure/local/custom）、`status` 默认 `disconnected`、`endpoint`、`api_key`（加密存储，响应脱敏）、`description`；**公共资源，不加 `created_by`** |
| `models` | `model_id` UK；`provider_id` FK CASCADE；`capabilities`（逗号列表）；`context_length` 默认 4096；`status` 默认 `available`；`input_price/output_price` DECIMAL(10,6) 默认 0、`currency` 默认 USD；`is_default`；**V3 新增 `created_by` BIGINT NULL（FK users SET NULL，INDEX）** |
| `agents` | `name`(200)、`type`（conversation/tool/analysis/creative/workflow）、`status` 默认 `draft`、`model_id` FK SET NULL（可空）、`config` JSON、`success_rate`、`call_count_7d`、`version`；**V3：`created_by` 由 VARCHAR(100) 原地改造为 BIGINT NULL（FK users SET NULL，INDEX）** |
| `agent_versions` | `agent_id` FK CASCADE、`version`、`config` JSON 快照、`changelog`、`is_current`、`published_by/published_at`；索引 `(agent_id, is_current)` |

### 3.3 Prompt 域（2 张）

| 表 | 要点 |
|---|---|
| `prompts` | `name`(200)、`category` 默认 general、`tags` JSON、`content` TEXT、`variables` JSON、`version` 默认 v0.1、`status` 默认 draft；**V3：`created_by` 原地改造为 BIGINT NULL** |
| `prompt_versions` | `prompt_id` FK CASCADE、`version`、`content` 快照、`is_current`、`published_by/published_at`；索引 `(prompt_id, is_current)` |

### 3.4 知识库域（3 张）

| 表 | 要点 |
|---|---|
| `knowledge_bases` | `status` 默认 empty（ready/indexing/error/empty）；冗余计数 `document_count/segment_count`；切分参数 `chunk_method/chunk_size/chunk_overlap`；检索参数 `retrieval_strategy`（vector/fulltext/hybrid，默认 hybrid）、`top_k`(5)、`similarity_threshold`(0.7)；**V3：`created_by` 原地改造为 BIGINT NULL** |
| `documents` | `knowledge_base_id` FK CASCADE；`file_type`（pdf/docx/md/txt/html/csv）、`minio_path`（文件本体在 MinIO）、`status` 默认 pending；`uploaded_by` |
| `segments` | `knowledge_base_id` + `document_id` 双 FK CASCADE；`position`；`word_count/token_count/hit_count` |

### 3.5 工具（1 张）

`tools`：`name` UK；`type`（builtin/http_api/custom_function）；`status` 默认 disabled；`config` JSON（因类型而异）；`function_definition` JSON（OpenAI Function Calling 格式）；`call_count_7d/success_rate/avg_latency`；**V3：`created_by` 原地改造为 BIGINT NULL**。

### 3.6 对话日志域（4 张，V3 待建）

| 表 | 要点 |
|---|---|
| `conversations` | `agent_id`（FK SET NULL，可空）、`agent_name` NOT NULL（快照，Agent 删除不丢名）、`user_id`（FK SET NULL）、`status` 默认 active、`turn_count/total_tokens/total_cost`(DECIMAL 12,6)/`total_duration`（ms）、`satisfaction`（positive/negative/NULL）、`started_at` NOT NULL、`ended_at`；索引 agent/user/status/satisfaction/started_at |
| `conversation_turns` | `conversation_id` FK CASCADE；`role`（user/assistant）、`content` TEXT、`input_tokens/output_tokens`、`model`（Trace 模型）；`created_at` 即轮次时间戳 |
| `turn_trace_steps` | `turn_id` FK CASCADE；`step_index`（0 起）、`type`（receive/retrieval/tool_call/prompt_build/llm_call/response）、`name`、`duration`、`detail` JSON |
| `conversation_annotations` | `conversation_id` **UNIQUE**（1:1）、`rating` 1-5、`tags` JSON、`notes`、`annotated_by/annotated_at` |

### 3.7 索引策略

- 唯一约束：`users.username/email`、`roles.code`、`permissions.code`、`models.model_id`、`tools.name`、`conversation_annotations.conversation_id`、关联表复合主键。
- 高频查询：会话列表（status/started_at）、审计筛选（module/username/created_at）、按库检索分段（`knowledge_base_id`）、按文档看分段（`document_id`）、资源归属过滤（各 `created_by`）。
- 统计冗余列（`document_count`、`call_count_7d` 等）由 Service 层维护，避免聚合扫描。
- `model_providers.name` 的去重由 Service 层校验（错误码 40001）；本期不加 DB UNIQUE，避免与当前接口既有行为扩大变更范围。`models.is_default` 至多一个默认值由 Service 层保证。

## 4. 约束与外键策略

| 场景 | 动作 | 理由 |
|---|---|---|
| 删除用户 | 资源 `created_by` → SET NULL | V3 对象归属：变公共资源，不删业务数据 |
| 删除角色/用户-角色 | 关联表 CASCADE | 关系消亡即删 |
| 删除 Agent/Prompt/知识库 | 版本表/文档/分段 CASCADE | 从属数据随之清理 |
| 删除模型 | `agents.model_id` SET NULL | 保留 Agent，快照能力由 `config` 承担 |
| 删除会话 | 轮次/Trace/标注 CASCADE | 日志整体清理 |
| 供应商 | `models.provider_id` CASCADE | 供应商下线则模型移除 |

## 5. V3 迁移与回填（对应 spec §6.2）

1. **原地改造**：`agents / prompts / knowledge_bases / tools` 的 `created_by` 由 `VARCHAR(100)`（用户名）改为 `BIGINT NULL`，不另建列。SQLite 上 Alembic 需通过 `op.batch_alter_table` 重建表实现类型变更；迁移前将旧用户名映射到临时 BIGINT 列（按 `users.username` 查 `users.id`），未匹配项写 NULL，再替换旧列并添加 FK/索引。MySQL 则按迁移脚本分步加临时列、回填、替换列，避免先改类型丢失原用户名。
2. **回填规则**：旧值按 username 查 `users.id` 写入；查不到 → NULL（公共资源）；种子数据 `created_by="admin"` 回填为 admin 的 user_id。
3. **新增列**：`models.created_by`、`roles.is_system`、`permissions.module`；**`model_providers` 不加 `created_by`**。
4. **新表**：`audit_logs`、对话日志域 4 表。
5. **展示**：Read schema `created_by` 语义改为用户 id，新增可选 `created_by_name`（Service 层 JOIN users）。
6. 全新空库：直接执行 `script.sql` + `init_data.sql` 即得目标形态；存量库：走 Alembic 迁移与 ORM 版 `init_data.py`，不要在存量库执行使用显式 ID 的 SQL 种子脚本。

## 6. Redis 键设计（NoSQL 层）

| 键 | 值 | TTL | 说明 |
|---|---|---|---|
| `captcha:{uuid}` | 4 位验证码 | 300s | 登录验证码；校验后立即删除（key 不可复用，spec §5.1） |
| `perm:{user_id}`（可选扩展） | 权限码 JSON | 60s | 非本期验收项；权限变更实时查库为准，仅加速读；若启用，角色权限、用户角色关系或账号启停变更后须主动 DEL 受影响用户的 `perm:{user_id}` |

JWT（HS256，30 分钟）payload：`sub`=user_id，**V3 新增 `role_codes`**（仅前端菜单展示；服务端不信任，实时查库）。

## 7. 初始化数据（init_data.sql 清单）

| 对象 | 数量 | 说明 |
|---|---|---|
| 用户 | 1 | `admin / 123456`（bcrypt 种子哈希；邮箱 admin@example.com，`is_superuser=1`，绑定 `super_admin`；SQL 种子保持存量演示口令，ORM `init_data.py` 按 spec §5.1 一次性升级为不少于 8 位，二者有意不同） |
| 角色 | 4 | `super_admin / admin / operator / viewer`（`is_system=1`） |
| 权限 | 33 + 12 | V3 模块码 33 个（agent 6、model 4、prompt 5、knowledge 5、tool 5、conversation 2、analytics 1、system 4、assistant 1）；遗留宽粒度码 12 个（`agent:*` 等，`module=NULL`，保留不删、不参与拦截） |
| 角色授权 | 118 条 | super_admin 45 + admin 45（全部 45 码，含 12 遗留码）；operator 21（业务 list/create/edit/test + conversation:list + analytics:view + assistant:use）；viewer 7（各模块 list + conversation:list + analytics:view） |
| 供应商 | 5 | OpenAI/Anthropic/通义/智谱/DeepSeek（`sk-demo-*` 为演示占位密钥） |
| 模型 | 10 | 默认 GPT-4o；价格与 `init_data.py` 一致 |
| Prompt | 4 + 4 版本 | 客服/代码审查/文案/翻译 |
| 知识库 | 3 + 4 文档 + 8 分段 | 产品帮助中心/公司制度/技术知识库 |
| 工具 | 4 | 天气/搜索/计算器/代码执行 |
| Agent | 4 + 4 版本 | 模型绑定按 model_id 显式映射 |

幂等策略：有唯一键的表 `INSERT IGNORE`；无唯一键表 `INSERT ... SELECT ... WHERE NOT EXISTS`；重复执行安全。

## 8. 验收自检

- [x] 表结构覆盖 spec §6.1 存量 + §6.2 变更 + 各 plan §4.3 全字段
- [x] `created_by` 归属规则与 §5.2.3 方案 A 一致（读放开、写收紧；NULL=公共资源）
- [x] 审计最小集（§5.2.7）字段与 action/module 词汇表一致
- [x] 演示数据与 `init_data.py` 对齐（5/10/4/3/4/4；文档 `word_count` 已与 ORM 种子值同步）
- [x] SQLite 差异在 `script.sql` 文末注释说明

---

## 审查记录

### AI 审核（2026-12-21）

- **结论**：按审查意见修订，待人工复核修订版。
- **修订项**：RBAC 授权数由 75 更正为 118；SQL 种子判重补充显式 ID/业务键防重，并明确仅用于全新空库；审计字段及索引与 plan 对齐；删除版本表冗余单列索引并同步图示；报告实体数、种子字数、默认模型/provider 去重约束、Redis 权限缓存失效规则及 SQLite/MySQL 迁移说明已更正；概念/物理 ER 图表名、标注表和 FK 列级连线已修订并重导 PNG。
- **验证**：10 张 PNG 均由文件头确认是 2560×1440；对 DDL、种子及报告做了静态核对。未在真实 MySQL 8 上执行 SQL。diagram-design 的 `self_check.py` / `verify_geometry.py` 因本机 Python Launcher 指向不存在的解释器而未能运行（`py -3` 报无法创建 `D:\\Python\\python.exe` 进程）。

### 人工审核

- **结论：通过（2026-12-21）**。用户已确认 AI 审核修订版。
- 本地提交与推送仍待用户提供单行中文 commit message；提交范围限定为 `docs/design/db/` 下的数据库设计交付物。
