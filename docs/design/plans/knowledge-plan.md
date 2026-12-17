# 知识库管理模块计划书（knowledge-plan.md）

> **基线**：`docs/prd/PROJECT_SPEC_V2.md` §5（`knowledge:*` 权限码 + 归属校验）、§5.6（审计：delete）、§7（`knowledge_bases.created_by` 改造）；`docs/PROJECT_SPEC.md`；`app/docs/05-知识库管理.md`。
> **文档定位**：只写设计文档（架构设计 / UI 设计 / 数据库设计），**不编写代码**。
> **关联**：授权机制见 [rbac-plan.md](rbac-plan.md)；Agent 绑定知识库见 [agent-plan.md](agent-plan.md)。

**Goal:** 知识库管理：知识库 CRUD 与分段/检索配置、文档上传/列表/删除/重试（MinIO 存储）、分段浏览/编辑/删除、检索测试；V2 接入 `knowledge:*` 权限码与归属校验，`knowledge_bases.created_by` 由用户名改造为 `users.id`。

**Architecture:** 前后端分离。后端 `src/modules/knowledge`（五件套，底层 MinIO 存文档）；API 层挂 `require_permission("knowledge:*")`，Service 层写操作以**所属知识库 owner** 判定归属；前端 `app/src/pages/knowledge/*` + `app/src/services/{api,mock}/knowledge.ts`。

**Tech Stack:** React 19 / TypeScript / Vite 7 / React Router v7 / Shadcn UI (Radix) / Tailwind CSS v4 / lucide-react；FastAPI / SQLAlchemy 2.0 async / Pydantic v2 / Alembic；MinIO 对象存储。

**Spec:** `docs/prd/PROJECT_SPEC_V2.md`

## 全局约束（Global Constraints）

- 前后端分离，非单体；前端仅 PC Web；统一 `/api/v1` 前缀、`ResponseSchema`、`PageResult`、`BizException`。
- 权限码：`knowledge:list` `knowledge:create` `knowledge:edit` `knowledge:delete` `knowledge:test`；精确匹配；持任一 `knowledge:*` 隐式拥有 `knowledge:list`。
- 两层授权（方案 A）：读接口仅权限码；写接口（更新/配置/删除/上传/重试/分段编辑与删除/检索测试）需**知识库 owner**（`knowledge_bases.created_by == user.id`）或超管，否则 `40302`；`created_by IS NULL` 为公共资源。
- 路由前缀：`/api/v1/knowledge-bases`。
- 审计：`DELETE /knowledge-bases/{id}`、`DELETE /knowledge-bases/{id}/documents/{doc_id}` 成功写 `audit_logs`（`module=knowledge`）。
- 本计划书只产出文档，不写代码。

## 审查重点（Review Focus）

- 归属判定以**知识库**为资源粒度：文档/分段没有独立 `created_by`，对他人知识库内文档/分段的写操作（上传、删除、重试、编辑分段、删除分段）同样按该知识库 `created_by` 判定 → `40302`。
- 读放开：`viewer` 可查看全部知识库、文档列表、分段列表（含他人创建），不做数据范围裁剪。
- 权限码与动作错配：`retrieval-test` 需 `knowledge:test`；上传文档/编辑分段/改配置属 `knowledge:edit`；删除知识库/文档属 `knowledge:delete`；只有 `knowledge:edit` 调 retrieval-test → `40301`。
- 文档重试：仅 `status=failed` 的文档可重试，否则 `43011`；重试后 `status` 置回 `pending`（与现状 `retry_document` 一致）。
- 删除知识库级联删除其下所有 `documents`、`segments`（`ON DELETE CASCADE`），并清理 MinIO 对象（尽力而为）。
- 存量知识库的 `created_by` 为用户名，迁移按 username 回填 `users.id`，找不到 → NULL。
- 文档上传类型限制不通过 → `43002`；文档/分段不属于该 `kb_id` 时视为不存在（`43002`/`43003`），不越权访问其他知识库资源。

---

## 1. 模块概述

| 项 | 内容 |
|---|---|
| 负责 | 知识库 CRUD 与配置、文档上传/列表/删除/重试、分段列表/编辑/删除、检索测试 |
| 后端模块 | `src/modules/knowledge` |
| 前端路由 | `/knowledge`、`/knowledge/create`、`/knowledge/:id`、`/knowledge/:id/documents`、`/knowledge/:id/segments`、`/knowledge/:id/test` |
| 权限码 | `knowledge:list` `knowledge:create` `knowledge:edit` `knowledge:delete` `knowledge:test` |
| PRD 条款 | §5.2、§5.3、§5.6、§7 |

---

## 2. 架构设计

### 2.1 后端架构

```
src/modules/knowledge/
├── api.py        # /api/v1/knowledge-bases；挂 get_current_user + require_permission
├── service.py    # 业务逻辑 + 归属校验（以 knowledge_base.created_by 判定）+ 审计写入
├── repository.py # KnowledgeBase / Document / Segment 数据访问
├── model.py      # ORM：knowledge_bases / documents / segments
└── schema.py     # Pydantic v2：KB Create/Update/Config/Read、DocumentRead、SegmentRead、RetrievalTest 入参与结果
```

- 关系：`documents.knowledge_base_id` → `knowledge_bases.id`（CASCADE）；`segments.knowledge_base_id` → `knowledge_bases.id`（CASCADE）；`segments.document_id` → `documents.id`（CASCADE）。
- 文档文件存储：MinIO，`documents.minio_path` 记录对象路径。
- Service 层归属判定统一取 `knowledge_base.created_by`。

### 2.2 接口清单（前缀 `/api/v1/knowledge-bases`）

| 方法 | 路径 | 说明 | V2 鉴权 | 归属校验 |
|---|---|---|---|---|
| POST | `` | 创建知识库（`created_by = current_user.id`） | `knowledge:create` | – |
| GET | `` | 分页列表（`page/page_size/keyword`；V2 扩展筛选参数 status） | `knowledge:list` | 无 |
| GET | `/{kb_id}` | 详情 | `knowledge:list` | 无 |
| PUT | `/{kb_id}` | 更新基本信息 | `knowledge:edit` | ✔（KB owner） |
| PUT | `/{kb_id}/config` | 更新分段/检索配置 | `knowledge:edit` | ✔ |
| DELETE | `/{kb_id}` | 删除知识库（级联文档/分段） | `knowledge:delete` | ✔ |
| POST | `/{kb_id}/documents` | 上传文档（multipart） | `knowledge:edit` | ✔ |
| GET | `/{kb_id}/documents` | 文档列表（分页） | `knowledge:list` | 无 |
| DELETE | `/{kb_id}/documents/{doc_id}` | 删除文档（级联分段） | `knowledge:delete` | ✔ |
| POST | `/{kb_id}/documents/{doc_id}/retry` | 重试失败文档 | `knowledge:edit` | ✔ |
| GET | `/{kb_id}/documents/{doc_id}/segments` | 文档分段列表（分页） | `knowledge:list` | 无 |
| GET | `/{kb_id}/segments` | 知识库分段列表（分页） | `knowledge:list` | 无 |
| PUT | `/{kb_id}/segments/{seg_id}` | 编辑分段 | `knowledge:edit` | ✔ |
| DELETE | `/{kb_id}/segments/{seg_id}` | 删除分段 | `knowledge:delete` | ✔ |
| POST | `/{kb_id}/retrieval-test` | 检索测试 | `knowledge:test` | ✔ |

### 2.3 错误码

| 业务码 | message | 触发 |
|---|---|---|
| `43001` | 知识库不存在 | 知识库详情/更新/配置/删除/文档/分段/检索测试查不到 |
| `43002` | 不支持的文件类型: {file_type} | 上传文档类型不在白名单 |
| `43002` | 文档不存在 | 文档不属于该知识库或查不到 |
| `43003` | 分段不存在 | 分段不属于该知识库或查不到 |
| `43011` | 只有失败的文档才能重试 | `retry` 时文档 `status != failed` |
| `40301` | 无权限 | 缺权限码 |
| `40302` | 无权限操作该资源 | 写操作非 KB owner 且非超管 |

### 2.4 前端架构

| 文件 | 说明 |
|---|---|
| `app/src/pages/knowledge/KnowledgeList.tsx` / `KnowledgeCreate.tsx` / `KnowledgeDetail.tsx` / `KnowledgeDocuments.tsx` / `KnowledgeSegments.tsx` / `KnowledgeTest.tsx` | 页面 |
| `app/src/services/api/knowledge.ts` | `getKnowledgeBases/getKnowledgeBase/createKnowledgeBase/updateKnowledgeBase/deleteKnowledgeBase/updateKnowledgeConfig/getDocuments/uploadDocument/deleteDocument/retryDocument/getSegments/getDocumentSegments/updateSegment/deleteSegment/retrievalTest` |
| `app/src/services/knowledge.ts` | Mock/API 切换 |
| `app/src/services/types/knowledge.ts` | `KnowledgeBase / Document / Segment / RetrievalTestResult` 类型 |
| `app/src/App.tsx` | 路由见 §1 |

- 权限显隐：「知识库」菜单需 `knowledge:list`；创建需 `knowledge:create`；编辑/配置/上传/重试/编辑分段需 `knowledge:edit` 且 KB owner；删除知识库/文档/分段需 `knowledge:delete` 且 KB owner；检索测试需 `knowledge:test` 且 KB owner（读放开不涉及 test）。
- 上传：文件选择 + 进度展示；文档状态轮询/手动刷新（`pending/processing/completed/failed`）；知识库状态 `ready/indexing/error/empty`（默认 `empty`）。

---

## 3. UI 设计（页面设计）

### 3.1 静态原型与设计规范

- 静态原型：`docs/ui/v5_kb.html`（知识库列表 / 文档管理 / 分段管理 / 检索测试 / 配置面板）。
- 设计规范：`docs/design/ui/ChenguangAgentDesign.md`；页面说明：`app/docs/05-知识库管理.md`。

### 3.2 页面清单

| 路由 | 页面 | 要点 |
|---|---|---|
| `/knowledge` | 知识库列表 | 搜索/状态筛选、分页、文档数/分段数摘要、创建入口 |
| `/knowledge/create` | 创建知识库 | 名称、描述、嵌入模型、分段方式/大小/重叠、检索策略/top_k/threshold |
| `/knowledge/:id` | 知识库详情 | 基本信息、配置摘要、文档/分段/测试入口 |
| `/knowledge/:id/documents` | 文档管理 | 上传、文档列表（文件名/类型/大小/状态/分段数/字数/上传时间）、删除、失败重试 |
| `/knowledge/:id/segments` | 分段管理 | 分段列表（位置/内容/字数/Token/命中次数）、编辑、删除 |
| `/knowledge/:id/test` | 检索测试 | 输入查询、展示召回分段与相似度分数 |

### 3.3 文档管理线框（`/knowledge/:id/documents`）

```
┌──────────────────────────────────────────────────────────────┐
│ 文档管理 · 客服知识库                 [上传文档] [检索测试]   │
│ [搜索文件名____]  [状态 ▼]                                    │
├──────────────────────────────────────────────────────────────┤
│ 文件名         类型   大小    状态      分段数  操作           │
│ FAQ.pdf        pdf    1.2MB  已完成    42      [查看分段] …   │
│ 手册.docx      docx   3.4MB  处理中    –       [查看分段] …   │
│ 旧版.txt       txt    80KB   失败      –       [重试] [删除]  │
├──────────────────────────────────────────────────────────────┤
│ 共 N 条                                          < 1 2 >   │
└──────────────────────────────────────────────────────────────┘
```

### 3.4 分段管理与检索测试

- 分段列表：位置序号 / 内容摘要（展开查看全文）/ 字数 / Token / 命中次数 / 操作（编辑弹窗、删除确认）。
- 检索测试：查询输入框 + TopK 展示卡片（分段内容、所属文档、相似度分）。
- 权限：无 `knowledge:edit` 不显示「上传文档」；文档行的删除/重试按 `knowledge:delete`/`knowledge:edit` + owner 显隐；`viewer` 仅可见「查看分段」。

---

## 4. 数据库设计

### 4.1 概念模型（类图）

```mermaid
classDiagram
    class KnowledgeBase {
        +bigint id
        +string name
        +string description
        +string status
        +int document_count
        +int segment_count
        +string embedding_model
        +string chunk_method
        +int chunk_size
        +int chunk_overlap
        +string retrieval_strategy
        +int top_k
        +float similarity_threshold
        +bigint created_by
    }
    class Document {
        +bigint id
        +bigint knowledge_base_id
        +string file_name
        +string file_type
        +string file_size
        +string minio_path
        +string status
        +int segment_count
        +int word_count
        +string error_message
        +string uploaded_by
        +datetime processed_at
    }
    class Segment {
        +bigint id
        +bigint knowledge_base_id
        +bigint document_id
        +int position
        +text content
        +int word_count
        +int token_count
        +int hit_count
    }
    class User {
        +bigint id
        +string username
    }

    KnowledgeBase "1" -- "*" Document : 包含
    Document "1" -- "*" Segment : 切分
    KnowledgeBase "1" -- "*" Segment : 拥有
    KnowledgeBase "*" -- "0..1" User : created_by (owner)
```

### 4.2 物理模型（ER 模型）

```mermaid
erDiagram
    knowledge_bases ||--o{ documents : "knowledge_base_id, ON DELETE CASCADE"
    knowledge_bases ||--o{ segments : "knowledge_base_id, ON DELETE CASCADE"
    documents ||--o{ segments : "document_id, ON DELETE CASCADE"
    users |o--o{ knowledge_bases : "created_by, ON DELETE SET NULL (V2)"

    knowledge_bases {
        bigint id PK
        varchar name "VARCHAR(200)"
        varchar description "VARCHAR(500)"
        varchar status "ready/indexing/error/empty，默认 empty"
        int document_count
        int segment_count
        varchar embedding_model "默认 text-embedding-ada-002"
        varchar chunk_method "fixed/sentence/paragraph，默认 fixed"
        int chunk_size "默认 500"
        int chunk_overlap "默认 50"
        varchar retrieval_strategy "vector/fulltext/hybrid，默认 hybrid"
        int top_k "默认 5"
        float similarity_threshold "默认 0.7"
        bigint created_by FK "V2: VARCHAR(100)→BIGINT，可空，SET NULL"
        datetime created_at
        datetime updated_at
    }
    documents {
        bigint id PK
        bigint knowledge_base_id FK "ON DELETE CASCADE"
        varchar file_name "VARCHAR(500)"
        varchar file_type "VARCHAR(50)：pdf/docx/md/txt/html/csv"
        varchar file_size "VARCHAR(50)"
        varchar minio_path "VARCHAR(1000)"
        varchar status "pending/processing/completed/failed"
        int segment_count
        int word_count
        text error_message
        varchar uploaded_by "VARCHAR(100)"
        datetime processed_at
        datetime created_at
        datetime updated_at
    }
    segments {
        bigint id PK
        bigint knowledge_base_id FK "ON DELETE CASCADE"
        bigint document_id FK "ON DELETE CASCADE"
        int position
        text content
        int word_count
        int token_count
        int hit_count
        datetime created_at
        datetime updated_at
    }
```

### 4.3 表结构说明

**knowledge_bases**

| 字段 | 类型 | 约束 | 默认 | 说明 |
|---|---|---|---|---|
| `id` | BIGINT | PK | – | 主键 |
| `name` | VARCHAR(200) | NOT NULL | – | 名称 |
| `description` | VARCHAR(500) | NULL | – | 描述 |
| `status` | VARCHAR(50) | NOT NULL | `empty` | 状态（`ready/indexing/error/empty`） |
| `document_count` | INT | NOT NULL | 0 | 文档数（冗余计数） |
| `segment_count` | INT | NOT NULL | 0 | 分段数（冗余计数） |
| `embedding_model` | VARCHAR(100) | NOT NULL | `text-embedding-ada-002` | 嵌入模型 |
| `chunk_method` | VARCHAR(20) | NOT NULL | `fixed` | 分段方式（`fixed/sentence/paragraph`） |
| `chunk_size` | INT | NOT NULL | 500 | 分段大小（tokens） |
| `chunk_overlap` | INT | NOT NULL | 50 | 重叠大小（tokens） |
| `retrieval_strategy` | VARCHAR(20) | NOT NULL | `hybrid` | 检索策略（`vector/fulltext/hybrid`） |
| `top_k` | INT | NOT NULL | 5 | 返回结果数 |
| `similarity_threshold` | FLOAT | NOT NULL | 0.7 | 相似度阈值 |
| `created_by` | BIGINT | NULL, FK → users.id (SET NULL), INDEX | NULL | **V2 改造**：原 VARCHAR(100) 用户名 → 用户 id，归属判定依据 |
| `created_at` / `updated_at` | DATETIME | NOT NULL | – | 时间戳 |

**documents**

| 字段 | 类型 | 约束 | 默认 | 说明 |
|---|---|---|---|---|
| `id` | BIGINT | PK | – | 主键 |
| `knowledge_base_id` | BIGINT | NOT NULL, FK → knowledge_bases.id (CASCADE), INDEX | – | 所属知识库 |
| `file_name` | VARCHAR(500) | NOT NULL | – | 文件名 |
| `file_type` | VARCHAR(50) | NOT NULL | – | 文件类型（`pdf/docx/md/txt/html/csv`） |
| `file_size` | VARCHAR(50) | NULL | – | 文件大小（展示值） |
| `minio_path` | VARCHAR(1000) | NULL | – | MinIO 对象路径 |
| `status` | VARCHAR(50) | NOT NULL | `pending` | `pending/processing/completed/failed` |
| `segment_count` | INT | NOT NULL | 0 | 分段数 |
| `word_count` | INT | NOT NULL | 0 | 字数 |
| `error_message` | TEXT | NULL | – | 失败原因 |
| `uploaded_by` | VARCHAR(100) | NULL | – | 上传者用户名（展示用） |
| `processed_at` | DATETIME | NULL | – | 处理完成时间 |
| `created_at` / `updated_at` | DATETIME | NOT NULL | – | 时间戳 |

**segments**

| 字段 | 类型 | 约束 | 默认 | 说明 |
|---|---|---|---|---|
| `id` | BIGINT | PK | – | 主键 |
| `knowledge_base_id` | BIGINT | NOT NULL, FK → knowledge_bases.id (CASCADE), INDEX | – | 所属知识库 |
| `document_id` | BIGINT | NOT NULL, FK → documents.id (CASCADE), INDEX | – | 所属文档 |
| `position` | INT | NOT NULL | – | 在文档中的位置序号 |
| `content` | TEXT | NOT NULL | – | 分段内容 |
| `word_count` | INT | NOT NULL | 0 | 字数 |
| `token_count` | INT | NOT NULL | 0 | Token 数 |
| `hit_count` | INT | NOT NULL | 0 | 检索命中次数 |
| `created_at` / `updated_at` | DATETIME | NOT NULL | – | 时间戳 |

### 4.4 V2 迁移

1. `knowledge_bases.created_by`：`VARCHAR(100) NULL` → `BIGINT NULL`，加 FK → `users.id` `ON DELETE SET NULL`、INDEX；按 username 回填，找不到置 NULL。
2. Read schema 新增 `created_by_name`（JOIN users，展示用）。
3. 审计：删除知识库/文档写 `audit_logs`（`module=knowledge`）。
4. 权限拦截：按 §2.2 挂权限码；写操作以 KB owner 判定归属 → `40302`。

---

## 5. 实施任务（无代码）

- [ ] **Task 1 — 权限码拦截**：`/knowledge-bases` 全部路由按 §2.2 挂 `require_permission`。
- [ ] **Task 2 — 归属校验**：Service 写操作（update/config/delete/upload/retry/segment edit/segment delete/retrieval-test）以 KB `created_by` 判定 → `40302`；读路径不加。
- [ ] **Task 3 — created_by 迁移与展示**：按 §4.4 迁移 + `created_by_name`。
- [ ] **Task 4 — 审计**：删除知识库/文档写 `audit_logs`。
- [ ] **Task 5 — 文档/分段归属范围校验**：doc/seg 不属于 `kb_id` 时返回 `43002`/`43003`。
- [ ] **Task 6 — 前端权限显隐**：菜单/按钮按权限码 + owner 显隐。
- [ ] **Task 7 — 回归验收**：按 §6。

---

## 6. 验收标准

- [ ] 匿名访问 `/knowledge-bases` → 401；`viewer` 读列表/详情/文档/分段成功、写 40301。
- [ ] `operator` 对他人知识库的更新/配置/删除/上传/重试/分段编辑/分段删除/检索测试 → 40302；对自己的成功；公共资源持权限码即可；超管任意成功。
- [ ] 有 `knowledge:edit` 无 `knowledge:test` 调用 retrieval-test → 40301。
- [ ] 非 `failed` 文档重试 → 43011；不支持的文件类型 → 43002；不存在分段 → 43003。
- [ ] 删除知识库级联清空 documents/segments；`audit_logs` 可查到 `delete/knowledge`。
- [ ] 存量知识库 `created_by` 已回填 admin user_id，`created_by_name` 正确。
- [ ] 前端：`viewer` 无上传/编辑/删除/重试/检索测试按钮；非 owner 的写操作按钮置灰。
