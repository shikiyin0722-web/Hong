# 模型管理模块计划书（model-plan.md）

> **基线**：`docs/prd/PROJECT_SPEC_V2.md` §5（`model:*` 权限码 + 归属校验）、§7（`models.created_by` 新增、`model_providers` 公共资源）；`docs/PROJECT_SPEC.md`；`app/docs/03-模型管理.md`。
> **文档定位**：只写设计文档（架构设计 / UI 设计 / 数据库设计），**不编写代码**。
> **关联**：授权机制见 [rbac-plan.md](rbac-plan.md)；Agent 绑定模型见 [agent-plan.md](agent-plan.md)。

**Goal:** 模型管理：模型供应商（Provider）与模型（Model）的 CRUD、供应商连接测试、模型测试页；V2 接入 `model:*` 权限码，`models.created_by` 新增（归属校验），`model_providers` 保持公共资源不加 `created_by`。

**Architecture:** 前后端分离。后端 `src/modules/provider`（供应商）与 `src/modules/model`（模型）两模块五件套；API 层挂 `require_permission("model:*")`，Service 层对 **models** 的写操作做归属校验；`model_providers` 只做权限码校验。前端 `app/src/pages/models/*` + `app/src/services/{api,mock}/model.ts`。

**Tech Stack:** React 19 / TypeScript / Vite 7 / React Router v7 / Shadcn UI (Radix) / Tailwind CSS v4 / lucide-react；FastAPI / SQLAlchemy 2.0 async / Pydantic v2 / Alembic。

**Spec:** `docs/prd/PROJECT_SPEC_V2.md`

## 全局约束（Global Constraints）

- 前后端分离，非单体；前端仅 PC Web；统一 `/api/v1` 前缀、`ResponseSchema`、`PageResult`、`BizException`。
- 权限码：`model:list` `model:create` `model:edit` `model:delete`，同时覆盖 models 与 providers 两组路由；精确匹配；持任一 `model:*` 隐式拥有 `model:list`。
- 两层授权（方案 A）：读接口仅权限码；`models` 写接口需 owner（`created_by == user.id`）或超管，否则 `40302`；`model_providers` 无 `created_by`，**不做归属校验**（公共资源）。
- 审计：`DELETE /models/{id}`、`DELETE /providers/{id}` 成功写 `audit_logs`（`module=model`）。
- `api_key` 为敏感字段：列表/详情响应脱敏（仅返回掩码，如 `sk-****abcd`），不返回明文。
- 本计划书只产出文档，不写代码。

## 审查重点（Review Focus）

- providers 无归属：任何持 `model:edit`/`model:delete` 的用户都可改/删供应商（公共资源，不返回 40302）；models 有归属，非 owner 写 → 40302。
- 存量 models 的 `created_by` 为 NULL（公共资源）→ 持权限码即可操作；新建模型 `created_by = 当前用户 id`。
- 供应商删除将级联删除其下 models（`ON DELETE CASCADE`），前端须二次确认并提示影响范围。
- 删除正在被 Agent 绑定的模型：`agents.model_id` 置 NULL（`SET NULL`），不阻塞删除、不报 45001。
- `api_key` 脱敏后仍可编辑：更新时若 `api_key` 未变更（空/掩码）沿用旧值，不把掩码写回库。
- 供应商 `POST /providers/{id}/test` 需 `model:edit` 权限；测试失败返回业务失败信息而非 500。
- `model_id`（外部模型标识）唯一性冲突返回 `41001`；`provider_id` 不存在返回 `41002`。

---

## 1. 模块概述

| 项 | 内容 |
|---|---|
| 负责 | 供应商管理（CRUD + 连接测试）、模型管理（CRUD + 测试）、模型测试页 |
| 后端模块 | `src/modules/provider`、`src/modules/model` |
| 前端路由 | `/models`、`/models/create`、`/models/:id/edit`、`/models/:id/test`、`/models/providers` |
| 权限码 | `model:list` `model:create` `model:edit` `model:delete` |
| PRD 条款 | §5.2、§5.3、§5.6、§7 |

---

## 2. 架构设计

### 2.1 后端架构

```
src/modules/provider/   # api.py / service.py / repository.py / model.py / schema.py
└── 路由前缀 /api/v1/providers；无 created_by，公共资源
src/modules/model/      # api.py / service.py / repository.py / model.py / schema.py
└── 路由前缀 /api/v1/models；V2 新增 created_by BIGINT NULL
```

- `models.provider_id` → `model_providers.id`（`ON DELETE CASCADE`）。
- Service 层：`ModelService` 写操作调用归属判定（公共资源 NULL 放行）；`ProviderService` 不做归属判定。
- 审计：两个删除接口成功写 `audit_logs`（`module=model`，`target_id` 为被删对象 id）。

### 2.2 接口清单

**供应商 `/api/v1/providers`**

| 方法 | 路径 | 说明 | V2 鉴权 | 归属 |
|---|---|---|---|---|
| POST | `/providers` | 创建供应商 | `model:create` | 无（公共） |
| GET | `/providers` | 分页列表（`page/page_size/keyword`；V2 扩展筛选参数 status/type） | `model:list` | 无 |
| GET | `/providers/{provider_id}` | 详情（api_key 脱敏） | `model:list` | 无 |
| PUT | `/providers/{provider_id}` | 更新 | `model:edit` | 无（公共） |
| DELETE | `/providers/{provider_id}` | 删除（级联 models） | `model:delete` | 无（公共） |
| POST | `/providers/{provider_id}/test` | 测试连接 | `model:edit` | 无 |

**模型 `/api/v1/models`**

| 方法 | 路径 | 说明 | V2 鉴权 | 归属 |
|---|---|---|---|---|
| POST | `/models` | 添加模型（`created_by = current_user.id`） | `model:create` | – |
| GET | `/models` | 分页列表（`page/page_size/keyword/provider_id`；V2 扩展筛选参数 status） | `model:list` | 无（读放开） |
| GET | `/models/{model_id}` | 详情 | `model:list` | 无 |
| PUT | `/models/{model_id}` | 更新 | `model:edit` | ✔ → 40302 |
| DELETE | `/models/{model_id}` | 删除 | `model:delete` | ✔ → 40302 |

> 模型测试页 `/models/:id/test` 为前端测试对话界面（调模型能力，V2 不新增后端接口）；入口按 `model:list`+登录显隐。

### 2.3 错误码

| 业务码 | message | 触发 |
|---|---|---|
| `40001` | 供应商 '{name}' 已存在 | 创建供应商名称冲突（现状 `update_provider` 不校验重名） |
| `40002` | 供应商不存在 | 供应商详情/更新/删除/测试查不到 |
| `41001` | 模型 '{model_id}' 已存在 | 创建模型 `model_id` 冲突（现状 `ModelUpdate` 不含 `model_id`） |
| `41002` | 供应商不存在 | 创建模型时 `provider_id` 不存在（现状 `ModelUpdate` 不含 `provider_id`） |
| `41003` | 模型不存在 | 模型详情/更新/删除查不到 |
| `40301` | 无权限 | 缺权限码 |
| `40302` | 无权限操作该资源 | models 写操作非 owner 且非超管 |

### 2.4 前端架构

| 文件 | 说明 |
|---|---|
| `app/src/pages/models/ModelList.tsx` / `ModelCreate.tsx` / `ModelEdit.tsx` / `ModelTest.tsx` / `ProviderList.tsx` | 页面 |
| `app/src/services/api/model.ts` | `getProviders/getProvider/createProvider/updateProvider/deleteProvider/testProvider/getModels/getModel/createModel/updateModel/deleteModel` |
| `app/src/services/model.ts` | Mock/API 切换 |
| `app/src/services/types/model.ts` | `Model / Provider` 类型 |
| `app/src/App.tsx` | 路由见 §1 |

- 权限显隐：「模型管理」菜单需 `model:list`；「添加模型/供应商」需 `model:create`；行内编辑/测试需 `model:edit`/`model:delete`（models 另加 owner 判定；providers 仅权限码）。
- API Key 表单项：`type="password"`，编辑时显示「已配置（保持不修改）」状态。

---

## 3. UI 设计（页面设计）

### 3.1 静态原型与设计规范

- 静态原型：`docs/ui/v3_models.html`（模型列表 / 模型表单 / 供应商管理 / 测试界面）。
- 设计规范：`docs/design/ui/ChenguangAgentDesign.md`；页面说明：`app/docs/03-模型管理.md`。

### 3.2 页面清单

| 路由 | 页面 | 要点 |
|---|---|---|
| `/models` | 模型列表 | 搜索/供应商/状态筛选、分页、默认模型标记、添加入口 |
| `/models/create` | 添加模型 | 名称、模型标识、供应商、能力标签、上下文长度、价格（输入/输出+币种）、默认开关、描述 |
| `/models/:id/edit` | 编辑模型 | 同表单回填 |
| `/models/:id/test` | 模型测试 | 输入消息测试模型响应（前端界面） |
| `/models/providers` | 供应商管理 | 供应商列表、新增/编辑弹窗、连接测试、删除（提示级联影响） |

### 3.3 模型列表线框（`/models`）

```
┌──────────────────────────────────────────────────────────────┐
│ 模型管理            [供应商管理]          [+ 添加模型]        │
│ [搜索名称/标识____]  [供应商 ▼]  [状态 ▼]                    │
├──────────────────────────────────────────────────────────────┤
│ 名称        模型标识        供应商     上下文   价格     操作  │
│ GPT-4o      gpt-4o          OpenAI     128K    $2.5/10  编辑… │
│ DeepSeek    deepseek-chat   深度求索    64K    ¥1/2     编辑… │
├──────────────────────────────────────────────────────────────┤
│ 共 N 条                                          < 1 2 >   │
└──────────────────────────────────────────────────────────────┘
```

### 3.4 供应商管理线框（`/models/providers`）

```
┌──────────────────────────────────────────────────────────────┐
│ 供应商管理                                      [+ 添加供应商] │
├──────────────────────────────────────────────────────────────┤
│ 名称      类型      端点                         状态   操作   │
│ OpenAI    openai    https://api.openai.com/v1   启用   测试/…│
│ 深度求索  deepseek  https://api.deepseek.com    启用   测试/…│
└──────────────────────────────────────────────────────────────┘
```

- 供应商表单字段：名称、类型（`openai/anthropic/aliyun/azure/local/custom`）、端点地址、API Key（密码框）、状态（`connected/disconnected/error`，新建默认 `disconnected`）、描述。
- 模型状态：`available`（默认）/不可用等（以现有类型定义为准）；币种默认 `USD`。
- 删除供应商弹窗提示：「将同时删除其下 N 个模型，且已绑定这些模型的 Agent 的模型绑定将被置空」。

---

## 4. 数据库设计

### 4.1 概念模型（类图）

```mermaid
classDiagram
    class ModelProvider {
        +bigint id
        +string name
        +string type
        +string status
        +string endpoint
        +string api_key
        +string description
    }
    class LLMModel {
        +bigint id
        +string name
        +string model_id
        +bigint provider_id
        +string capabilities
        +int context_length
        +string status
        +decimal input_price
        +decimal output_price
        +string currency
        +boolean is_default
        +string description
        +bigint created_by
    }
    class User {
        +bigint id
        +string username
    }
    class Agent {
        +bigint id
        +bigint model_id
    }

    ModelProvider "1" -- "*" LLMModel : provider_id
    LLMModel "*" -- "0..1" User : created_by (V2 新增)
    LLMModel "1" -- "*" Agent : model_id
```

### 4.2 物理模型（ER 模型）

```mermaid
erDiagram
    model_providers ||--o{ models : "provider_id, ON DELETE CASCADE"
    users |o--o{ models : "created_by, ON DELETE SET NULL (V2 新增)"
    models |o--o{ agents : "model_id, ON DELETE SET NULL"

    model_providers {
        bigint id PK
        varchar name "VARCHAR(100)，唯一性由 service 查重（ORM 无 UNIQUE 约束）"
        varchar type "openai/anthropic/aliyun/azure/local/custom"
        varchar status "connected/disconnected/error，默认 disconnected"
        varchar endpoint "VARCHAR(500)"
        text api_key "敏感，响应脱敏"
        varchar description
        datetime created_at
        datetime updated_at
    }
    models {
        bigint id PK
        varchar name "VARCHAR(100)"
        varchar model_id "UNIQUE"
        bigint provider_id FK "ON DELETE CASCADE"
        varchar capabilities "VARCHAR(500)"
        int context_length "默认 4096"
        varchar status "默认 available"
        decimal input_price "NUMERIC(10,6)"
        decimal output_price "NUMERIC(10,6)"
        varchar currency "默认 USD"
        boolean is_default
        varchar description
        bigint created_by FK "V2 新增，可空，SET NULL"
        datetime created_at
        datetime updated_at
    }
```

### 4.3 表结构说明

**model_providers**（V2 无结构变更；**不加** `created_by`）

| 字段 | 类型 | 约束 | 默认 | 说明 |
|---|---|---|---|---|
| `id` | BIGINT | PK | – | 主键 |
| `name` | VARCHAR(100) | NOT NULL（唯一性由 service 查重，ORM 无 UNIQUE 约束） | – | 供应商名称 |
| `type` | VARCHAR(50) | NOT NULL | – | 供应商类型（`openai/anthropic/aliyun/azure/local/custom`） |
| `status` | VARCHAR(50) | NOT NULL | `disconnected` | 状态（`connected/disconnected/error`） |
| `endpoint` | VARCHAR(500) | NOT NULL | – | API 端点地址 |
| `api_key` | TEXT | NULL | – | API Key（敏感） |
| `description` | VARCHAR(500) | NULL | – | 描述 |
| `created_at` / `updated_at` | DATETIME | NOT NULL | – | 时间戳 |

**models**

| 字段 | 类型 | 约束 | 默认 | 说明 |
|---|---|---|---|---|
| `id` | BIGINT | PK | – | 主键 |
| `name` | VARCHAR(100) | NOT NULL | – | 显示名称 |
| `model_id` | VARCHAR(100) | NOT NULL, UNIQUE | – | 外部模型标识 |
| `provider_id` | BIGINT | NOT NULL, FK → model_providers.id (CASCADE), INDEX | – | 所属供应商 |
| `capabilities` | VARCHAR(500) | NULL | – | 能力标签（如 chat/vision/function_call） |
| `context_length` | INT | NOT NULL | 4096 | 上下文长度 |
| `status` | VARCHAR(50) | NOT NULL | `available` | 状态 |
| `input_price` | NUMERIC(10,6) | NOT NULL | 0 | 输入单价 |
| `output_price` | NUMERIC(10,6) | NOT NULL | 0 | 输出单价 |
| `currency` | VARCHAR(10) | NOT NULL | `USD` | 币种 |
| `is_default` | BOOLEAN | NOT NULL | false | 默认模型 |
| `description` | TEXT | NULL | – | 描述 |
| `created_by` | BIGINT | NULL, FK → users.id (SET NULL), INDEX | NULL | **V2 新增**；存量 NULL（公共资源） |
| `created_at` / `updated_at` | DATETIME | NOT NULL | – | 时间戳 |

### 4.4 V2 迁移

1. `models.created_by` 新增 `BIGINT NULL`，FK → `users.id` `ON DELETE SET NULL`，INDEX；存量行 `NULL`（公共资源）。
2. `model_providers` 不变（无 `created_by`，不做归属校验）。
3. Read schema：`ModelRead` 新增 `created_by`（id）与 `created_by_name`（JOIN users，展示用）。
4. 审计：模型/供应商删除写入 `audit_logs`（`module=model`）。
5. 权限拦截：按 §2.2 挂权限码；models 写操作加归属校验。

---

## 5. 实施任务（无代码）

- [ ] **Task 1 — 权限码拦截**：providers/models 路由按 §2.2 挂 `require_permission`。
- [ ] **Task 2 — models 归属校验**：`ModelService` 写操作（update/delete）加 owner 判定 → `40302`；providers 不加。
- [ ] **Task 3 — created_by 新增与展示**：按 §4.4 迁移 + `created_by_name`。
- [ ] **Task 4 — 敏感字段脱敏**：`ProviderRead`/`ModelRead` 的 `api_key` 返回掩码；更新时未改则保留原值。
- [ ] **Task 5 — 审计**：删除模型/供应商写 `audit_logs`。
- [ ] **Task 6 — 前端权限显隐 + 供应商删除提示**。
- [ ] **Task 7 — 回归验收**：按 §6。

---

## 6. 验收标准

- [ ] 匿名调用 `/providers`、`/models` → 401；`viewer` 读成功、写 40301。
- [ ] `operator` 对他人创建的模型 edit/delete → 40302；对公共模型（`created_by IS NULL`）→ 成功；对自己的 → 成功。
- [ ] 任意持 `model:edit` 的用户可改供应商、测试连接（不返回 40302）。
- [ ] 供应商/模型名称/标识冲突返回对应错误码（40001/41001）；不存在返回 40002/41002/41003。
- [ ] 删除供应商后其下模型级联删除；删除模型后绑定 Agent 的 `model_id` 变为 NULL。
- [ ] 供应商详情/列表响应中 `api_key` 为脱敏值；更新时未修改不会覆盖真实 key。
- [ ] 删除模型/供应商后 `audit_logs` 有 `delete / model` 记录。
- [ ] 前端：`viewer` 不显示添加/编辑/删除/测试按钮；非 owner 的模型编辑/删除置灰。
