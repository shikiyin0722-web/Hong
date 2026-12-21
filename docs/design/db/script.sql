-- ============================================================================
-- 辰光 Agent 平台 · 数据库建库脚本（DDL）
-- 基线: docs/prd/PROJECT_SPEC_V3.md §6 数据模型 + docs/design/plans/* §4 数据库设计
-- ----------------------------------------------------------------------------
-- 目标方言 : MySQL 8.x（生产）
-- 本地开发 : SQLite（chenguang.db，经 SQLAlchemy ORM + Alembic 自动生成；
--            差异点见文末「SQLite 差异」注释，脚本本身按 MySQL 编写）
-- 字符集   : utf8mb4 / utf8mb4_unicode_ci
-- 引擎     : InnoDB（支持外键、事务）
-- 表数量   : 20 张
--            RBAC 核心   5 : users / roles / permissions / user_roles / role_permissions
--            审计        1 : audit_logs
--            模型域      4 : model_providers / models / agents / agent_versions
--            Prompt 域   2 : prompts / prompt_versions
--            知识库域    3 : knowledge_bases / documents / segments
--            工具        1 : tools
--            对话日志域  4 : conversations / conversation_turns / turn_trace_steps / conversation_annotations
-- 统一约定 : 业务表均含 id(BIGINT 自增主键) + created_at + updated_at；
--            audit_logs 为追加日志表，仅 created_at，无 updated_at。
-- 执行顺序 : 先执行本脚本（建表），再执行 init_data.sql（初始化数据）。
-- ============================================================================

CREATE DATABASE IF NOT EXISTS `chenguang`
  DEFAULT CHARACTER SET utf8mb4
  DEFAULT COLLATE utf8mb4_unicode_ci;
USE `chenguang`;

SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;

-- ============================================================================
-- 一、RBAC 核心（5 表）
-- ============================================================================

-- 用户表
CREATE TABLE `users` (
  `id`              BIGINT       NOT NULL AUTO_INCREMENT COMMENT '主键',
  `username`        VARCHAR(50)  NOT NULL COMMENT '用户名',
  `email`           VARCHAR(100) NOT NULL COMMENT '邮箱',
  `hashed_password` VARCHAR(255) NOT NULL COMMENT '密码哈希（bcrypt）',
  `is_active`       TINYINT(1)   NOT NULL DEFAULT 1 COMMENT '是否启用（1=启用,0=禁用）',
  `is_superuser`    TINYINT(1)   NOT NULL DEFAULT 0 COMMENT '是否超级管理员（跳过业务模块两层检查）',
  `last_login`      DATETIME     NULL COMMENT '最后登录时间',
  `created_at`      DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at`      DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_users_username` (`username`),
  UNIQUE KEY `uq_users_email` (`email`)
) ENGINE=InnoDB COMMENT='用户表';

-- 角色表（V3 新增 is_system）
CREATE TABLE `roles` (
  `id`          BIGINT       NOT NULL AUTO_INCREMENT COMMENT '主键',
  `code`        VARCHAR(100) NOT NULL COMMENT '角色编码',
  `name`        VARCHAR(100) NOT NULL COMMENT '角色名称',
  `description` VARCHAR(200) NULL COMMENT '角色描述',
  `is_system`   TINYINT(1)   NOT NULL DEFAULT 0 COMMENT '内置角色标记（V3 新增；内置=1 不可删除, 规划错误码 35002）',
  `created_at`  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at`  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_roles_code` (`code`)
) ENGINE=InnoDB COMMENT='角色表';

-- 权限表（V3 新增 module）
CREATE TABLE `permissions` (
  `id`          BIGINT       NOT NULL AUTO_INCREMENT COMMENT '主键',
  `code`        VARCHAR(100) NOT NULL COMMENT '权限编码（<module>:<action>，精确匹配）',
  `name`        VARCHAR(100) NOT NULL COMMENT '权限名称',
  `description` VARCHAR(200) NULL COMMENT '权限描述',
  `module`      VARCHAR(50)  NULL COMMENT '所属模块（V3 新增，用于权限页筛选/分组；遗留码=NULL）',
  `created_at`  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at`  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_permissions_code` (`code`),
  KEY `idx_permissions_module` (`module`)
) ENGINE=InnoDB COMMENT='权限表';

-- 用户-角色关联表（复合主键，防重复；删除用户/角色级联清理）
CREATE TABLE `user_roles` (
  `user_id`   BIGINT NOT NULL COMMENT '用户ID',
  `role_id`   BIGINT NOT NULL COMMENT '角色ID',
  PRIMARY KEY (`user_id`, `role_id`),
  KEY `idx_user_roles_role` (`role_id`),
  CONSTRAINT `fk_user_roles_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_user_roles_role` FOREIGN KEY (`role_id`) REFERENCES `roles` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB COMMENT='用户-角色关联表';

-- 角色-权限关联表（复合主键，防重复；删除角色/权限级联清理）
CREATE TABLE `role_permissions` (
  `role_id`       BIGINT NOT NULL COMMENT '角色ID',
  `permission_id` BIGINT NOT NULL COMMENT '权限ID',
  PRIMARY KEY (`role_id`, `permission_id`),
  KEY `idx_role_permissions_perm` (`permission_id`),
  CONSTRAINT `fk_role_perm_role` FOREIGN KEY (`role_id`) REFERENCES `roles` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_role_perm_perm` FOREIGN KEY (`permission_id`) REFERENCES `permissions` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB COMMENT='角色-权限关联表';

-- ============================================================================
-- 二、审计日志（1 表，V3 新增，追加写、无 updated_at）
-- ============================================================================

CREATE TABLE `audit_logs` (
  `id`         BIGINT       NOT NULL AUTO_INCREMENT COMMENT '主键',
  `user_id`    BIGINT       NULL COMMENT '操作者用户ID（登录失败/未知用户时可空）',
  `username`   VARCHAR(100) NULL COMMENT '操作者用户名（冗余快照，用户删除后仍可追溯）',
  `action`     VARCHAR(50)  NOT NULL COMMENT '操作类型：login_success/login_fail/create/update/delete',
  `module`     VARCHAR(50)  NOT NULL COMMENT '模块：auth/user/role/permission/agent/model/prompt/knowledge/tool/conversation',
  `target_id`  BIGINT       NULL COMMENT '操作对象ID（资源ID，可空）',
  `detail`     TEXT         NULL COMMENT '详情（JSON 文本）',
  `ip_address` VARCHAR(64)  NULL COMMENT '来源IP',
  `created_at` DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '发生时间',
  PRIMARY KEY (`id`),
  KEY `idx_audit_user_id` (`user_id`),
  KEY `idx_audit_module` (`module`),
  KEY `idx_audit_action` (`action`),
  KEY `idx_audit_username` (`username`),
  KEY `idx_audit_created_at` (`created_at`),
  CONSTRAINT `fk_audit_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB COMMENT='审计日志表（登录成败、系统管理写操作、业务资源删除）';

-- ============================================================================
-- 三、模型域（4 表）
-- ============================================================================

-- 模型供应商表（公共资源，不加 created_by）
CREATE TABLE `model_providers` (
  `id`          BIGINT       NOT NULL AUTO_INCREMENT COMMENT '主键',
  `name`        VARCHAR(100) NOT NULL COMMENT '供应商名称（唯一性由 service 层查重，无 DB UNIQUE）',
  `type`        VARCHAR(50)  NOT NULL COMMENT '类型：openai/anthropic/aliyun/azure/local/custom',
  `status`      VARCHAR(50)  NOT NULL DEFAULT 'disconnected' COMMENT '连接状态：connected/disconnected/error（默认 disconnected）',
  `endpoint`    VARCHAR(500) NOT NULL COMMENT 'API 端点地址',
  `api_key`     TEXT         NULL COMMENT 'API 密钥（加密存储，响应脱敏）',
  `description` VARCHAR(500) NULL COMMENT '供应商描述',
  `created_at`  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at`  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`),
  KEY `idx_providers_type` (`type`),
  KEY `idx_providers_status` (`status`)
) ENGINE=InnoDB COMMENT='模型供应商表';

-- 大语言模型表（V3 新增 created_by）
CREATE TABLE `models` (
  `id`            BIGINT        NOT NULL AUTO_INCREMENT COMMENT '主键',
  `name`          VARCHAR(100)  NOT NULL COMMENT '模型显示名称',
  `model_id`      VARCHAR(100)  NOT NULL COMMENT '模型标识符（如 gpt-4o）',
  `provider_id`   BIGINT        NOT NULL COMMENT '所属供应商ID',
  `capabilities`  VARCHAR(500)  NULL COMMENT '能力标签（逗号分隔）：function_call,vision,streaming',
  `context_length` INT          NOT NULL DEFAULT 4096 COMMENT '上下文窗口大小',
  `status`        VARCHAR(50)   NOT NULL DEFAULT 'available' COMMENT '状态：available/unavailable/rate_limited（默认 available）',
  `input_price`   DECIMAL(10,6) NOT NULL DEFAULT 0 COMMENT '输入价格（每 1K tokens）',
  `output_price`  DECIMAL(10,6) NOT NULL DEFAULT 0 COMMENT '输出价格（每 1K tokens）',
  `currency`      VARCHAR(10)   NOT NULL DEFAULT 'USD' COMMENT '货币单位',
  `is_default`    TINYINT(1)    NOT NULL DEFAULT 0 COMMENT '是否为默认模型',
  `description`   TEXT          NULL COMMENT '模型描述',
  `created_by`    BIGINT        NULL COMMENT '创建者用户ID（V3 新增；NULL=公共资源）',
  `created_at`    DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at`    DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_models_model_id` (`model_id`),
  KEY `idx_models_provider` (`provider_id`),
  KEY `idx_models_status` (`status`),
  KEY `idx_models_created_by` (`created_by`),
  CONSTRAINT `fk_models_provider` FOREIGN KEY (`provider_id`) REFERENCES `model_providers` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_models_creator` FOREIGN KEY (`created_by`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB COMMENT='大语言模型表';

-- Agent 表（V3: created_by VARCHAR→BIGINT 原地改造）
CREATE TABLE `agents` (
  `id`             BIGINT        NOT NULL AUTO_INCREMENT COMMENT '主键',
  `name`           VARCHAR(200)  NOT NULL COMMENT 'Agent 名称',
  `description`    TEXT          NULL COMMENT '描述',
  `type`           VARCHAR(50)   NOT NULL COMMENT '类型：conversation/tool/analysis/creative/workflow',
  `status`         VARCHAR(50)   NOT NULL DEFAULT 'draft' COMMENT '状态：active/inactive/error/draft（默认 draft）',
  `model_id`       BIGINT        NULL COMMENT '关联模型ID（模型删除置空，保留快照能力由 config 承担）',
  `config`         JSON          NULL COMMENT 'Agent 完整配置（模型参数/提示词/工具/知识库绑定）',
  `success_rate`   DECIMAL(5,2)  NOT NULL DEFAULT 0 COMMENT '成功率 %',
  `call_count_7d`  INT           NOT NULL DEFAULT 0 COMMENT '近 7 天调用次数',
  `version`        VARCHAR(50)   NOT NULL DEFAULT 'v0.1' COMMENT '当前版本号',
  `created_by`     BIGINT        NULL COMMENT '创建者用户ID（V3: VARCHAR(100)→BIGINT，NULL=公共资源）',
  `created_at`     DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at`     DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`),
  KEY `idx_agents_status` (`status`),
  KEY `idx_agents_type` (`type`),
  KEY `idx_agents_model` (`model_id`),
  KEY `idx_agents_created_by` (`created_by`),
  CONSTRAINT `fk_agents_model` FOREIGN KEY (`model_id`) REFERENCES `models` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_agents_creator` FOREIGN KEY (`created_by`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB COMMENT='Agent 表';

-- Agent 版本表
CREATE TABLE `agent_versions` (
  `id`           BIGINT       NOT NULL AUTO_INCREMENT COMMENT '主键',
  `agent_id`     BIGINT       NOT NULL COMMENT '所属 Agent ID',
  `version`      VARCHAR(50)  NOT NULL COMMENT '版本号',
  `config`       JSON         NULL COMMENT '该版本的配置快照',
  `changelog`    VARCHAR(500) NULL COMMENT '变更说明',
  `is_current`   TINYINT(1)   NOT NULL DEFAULT 0 COMMENT '是否为当前版本',
  `published_by` VARCHAR(100) NULL COMMENT '发布者',
  `published_at` DATETIME     NULL COMMENT '发布时间',
  `created_at`   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at`   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`),
  KEY `idx_agent_versions_current` (`agent_id`, `is_current`),
  CONSTRAINT `fk_agent_versions_agent` FOREIGN KEY (`agent_id`) REFERENCES `agents` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB COMMENT='Agent 版本表';

-- ============================================================================
-- 四、Prompt 域（2 表）
-- ============================================================================

-- Prompt 模板表（V3: created_by VARCHAR→BIGINT 原地改造）
CREATE TABLE `prompts` (
  `id`           BIGINT       NOT NULL AUTO_INCREMENT COMMENT '主键',
  `name`         VARCHAR(200) NOT NULL COMMENT 'Prompt 名称',
  `description`  VARCHAR(500) NULL COMMENT '描述',
  `category`     VARCHAR(50)  NOT NULL DEFAULT 'general' COMMENT '分类（默认 general）',
  `tags`         JSON         NULL COMMENT '标签列表（JSON 数组）',
  `content`      TEXT         NOT NULL COMMENT 'Prompt 正文内容',
  `variables`    JSON         NULL COMMENT '变量定义（JSON 数组）',
  `version`      VARCHAR(50)  NOT NULL DEFAULT 'v0.1' COMMENT '当前版本号（默认 v0.1）',
  `status`       VARCHAR(50)  NOT NULL DEFAULT 'draft' COMMENT '状态：draft/published（默认 draft）',
  `created_by`   BIGINT       NULL COMMENT '创建者用户ID（V3: VARCHAR(100)→BIGINT，NULL=公共资源）',
  `created_at`   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at`   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`),
  KEY `idx_prompts_category` (`category`),
  KEY `idx_prompts_status` (`status`),
  KEY `idx_prompts_created_by` (`created_by`),
  CONSTRAINT `fk_prompts_creator` FOREIGN KEY (`created_by`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB COMMENT='Prompt 模板表';

-- Prompt 版本表
CREATE TABLE `prompt_versions` (
  `id`           BIGINT       NOT NULL AUTO_INCREMENT COMMENT '主键',
  `prompt_id`    BIGINT       NOT NULL COMMENT '所属 Prompt ID',
  `version`      VARCHAR(50)  NOT NULL COMMENT '版本号',
  `content`      TEXT         NOT NULL COMMENT '该版本的内容快照',
  `changelog`    VARCHAR(500) NULL COMMENT '变更说明',
  `is_current`   TINYINT(1)   NOT NULL DEFAULT 0 COMMENT '是否为当前版本',
  `published_by` VARCHAR(100) NULL COMMENT '发布者',
  `published_at` DATETIME     NULL COMMENT '发布时间',
  `created_at`   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at`   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`),
  KEY `idx_prompt_versions_current` (`prompt_id`, `is_current`),
  CONSTRAINT `fk_prompt_versions_prompt` FOREIGN KEY (`prompt_id`) REFERENCES `prompts` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB COMMENT='Prompt 版本表';

-- ============================================================================
-- 五、知识库域（3 表）
-- ============================================================================

-- 知识库表（V3: created_by VARCHAR→BIGINT 原地改造）
CREATE TABLE `knowledge_bases` (
  `id`                    BIGINT       NOT NULL AUTO_INCREMENT COMMENT '主键',
  `name`                  VARCHAR(200) NOT NULL COMMENT '知识库名称',
  `description`           VARCHAR(500) NULL COMMENT '描述',
  `status`                VARCHAR(50)  NOT NULL DEFAULT 'empty' COMMENT '状态：ready/indexing/error/empty（默认 empty）',
  `document_count`        INT          NOT NULL DEFAULT 0 COMMENT '文档数量（冗余计数）',
  `segment_count`         INT          NOT NULL DEFAULT 0 COMMENT '分段数量（冗余计数）',
  `embedding_model`       VARCHAR(100) NOT NULL DEFAULT 'text-embedding-ada-002' COMMENT '向量化模型',
  `chunk_method`          VARCHAR(20)  NOT NULL DEFAULT 'fixed' COMMENT '分段方式：fixed/sentence/paragraph（默认 fixed）',
  `chunk_size`            INT          NOT NULL DEFAULT 500 COMMENT '分段大小（tokens）',
  `chunk_overlap`         INT          NOT NULL DEFAULT 50 COMMENT '重叠大小（tokens）',
  `retrieval_strategy`    VARCHAR(20)  NOT NULL DEFAULT 'hybrid' COMMENT '检索策略：vector/fulltext/hybrid（默认 hybrid）',
  `top_k`                 INT          NOT NULL DEFAULT 5 COMMENT '返回结果数',
  `similarity_threshold`  DECIMAL(5,4) NOT NULL DEFAULT 0.7000 COMMENT '相似度阈值（0~1，ORM 逻辑类型 float）',
  `created_by`            BIGINT       NULL COMMENT '创建者用户ID（V3: VARCHAR(100)→BIGINT，NULL=公共资源）',
  `created_at`            DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at`            DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`),
  KEY `idx_knowledge_status` (`status`),
  KEY `idx_knowledge_created_by` (`created_by`),
  CONSTRAINT `fk_knowledge_creator` FOREIGN KEY (`created_by`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB COMMENT='知识库表';

-- 文档表（文件存 MinIO，此处存元数据）
CREATE TABLE `documents` (
  `id`               BIGINT        NOT NULL AUTO_INCREMENT COMMENT '主键',
  `knowledge_base_id` BIGINT       NOT NULL COMMENT '所属知识库ID',
  `file_name`        VARCHAR(500)  NOT NULL COMMENT '文件名',
  `file_type`        VARCHAR(50)   NOT NULL COMMENT '文件类型：pdf/docx/md/txt/html/csv',
  `file_size`        VARCHAR(50)   NULL COMMENT '文件大小（展示用）',
  `minio_path`       VARCHAR(1000) NULL COMMENT 'MinIO 存储路径',
  `status`           VARCHAR(50)   NOT NULL DEFAULT 'pending' COMMENT '处理状态：pending/processing/completed/failed（默认 pending）',
  `segment_count`    INT           NOT NULL DEFAULT 0 COMMENT '分段数量',
  `word_count`       INT           NOT NULL DEFAULT 0 COMMENT '字数',
  `error_message`    TEXT          NULL COMMENT '错误信息（失败时）',
  `uploaded_by`      VARCHAR(100)  NULL COMMENT '上传者用户名',
  `processed_at`     DATETIME      NULL COMMENT '处理完成时间',
  `created_at`       DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at`       DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`),
  KEY `idx_documents_kb` (`knowledge_base_id`),
  KEY `idx_documents_status` (`status`),
  CONSTRAINT `fk_documents_kb` FOREIGN KEY (`knowledge_base_id`) REFERENCES `knowledge_bases` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB COMMENT='知识库文档表（元数据）';

-- 文档分段表
CREATE TABLE `segments` (
  `id`                BIGINT       NOT NULL AUTO_INCREMENT COMMENT '主键',
  `knowledge_base_id` BIGINT       NOT NULL COMMENT '所属知识库ID（冗余，便于直接按库检索）',
  `document_id`       BIGINT       NOT NULL COMMENT '所属文档ID',
  `position`          INT          NOT NULL COMMENT '在文档中的位置序号',
  `content`           TEXT         NOT NULL COMMENT '分段内容',
  `word_count`        INT          NOT NULL DEFAULT 0 COMMENT '字数',
  `token_count`       INT          NOT NULL DEFAULT 0 COMMENT 'Token 数',
  `hit_count`         INT          NOT NULL DEFAULT 0 COMMENT '检索命中次数',
  `created_at`        DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at`        DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`),
  KEY `idx_segments_kb` (`knowledge_base_id`),
  KEY `idx_segments_doc` (`document_id`),
  CONSTRAINT `fk_segments_kb` FOREIGN KEY (`knowledge_base_id`) REFERENCES `knowledge_bases` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_segments_doc` FOREIGN KEY (`document_id`) REFERENCES `documents` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB COMMENT='文档分段表';

-- ============================================================================
-- 六、工具（1 表，V3: created_by VARCHAR→BIGINT 原地改造）
-- ============================================================================

CREATE TABLE `tools` (
  `id`                 BIGINT        NOT NULL AUTO_INCREMENT COMMENT '主键',
  `name`               VARCHAR(200)  NOT NULL COMMENT '工具名称（唯一）',
  `description`        TEXT          NULL COMMENT '工具描述',
  `type`               VARCHAR(50)   NOT NULL COMMENT '工具类型：builtin/http_api/custom_function',
  `status`             VARCHAR(50)   NOT NULL DEFAULT 'disabled' COMMENT '状态：enabled/disabled/error（默认 disabled）',
  `config`             JSON          NULL COMMENT '工具配置（因类型而异）',
  `function_definition` JSON         NULL COMMENT 'Function Calling 定义（OpenAI 格式）',
  `call_count_7d`      INT           NOT NULL DEFAULT 0 COMMENT '近 7 天调用次数',
  `success_rate`       DECIMAL(5,2)  NOT NULL DEFAULT 0 COMMENT '成功率 %',
  `avg_latency`        INT           NOT NULL DEFAULT 0 COMMENT '平均延迟 ms',
  `created_by`         BIGINT        NULL COMMENT '创建者用户ID（V3: VARCHAR(100)→BIGINT，NULL=公共资源）',
  `created_at`         DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at`         DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_tools_name` (`name`),
  KEY `idx_tools_type` (`type`),
  KEY `idx_tools_status` (`status`),
  KEY `idx_tools_created_by` (`created_by`),
  CONSTRAINT `fk_tools_creator` FOREIGN KEY (`created_by`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB COMMENT='工具表';

-- ============================================================================
-- 七、对话日志域（4 表，V3 待建模块；工作台/统计从本域聚合只读）
-- ============================================================================

-- 会话主表
CREATE TABLE `conversations` (
  `id`             BIGINT        NOT NULL AUTO_INCREMENT COMMENT '主键',
  `agent_id`       BIGINT        NULL COMMENT '所属 Agent ID（Agent 删除置空，保留名称快照）',
  `agent_name`     VARCHAR(200)  NOT NULL COMMENT 'Agent 名称快照（列表展示，避免 JOIN 丢失）',
  `user_id`        BIGINT        NULL COMMENT '发起用户ID（用户删除置空）',
  `status`         VARCHAR(20)   NOT NULL DEFAULT 'active' COMMENT '状态：active/completed/error（默认 active）',
  `turn_count`     INT           NOT NULL DEFAULT 0 COMMENT '轮次数',
  `total_tokens`   INT           NOT NULL DEFAULT 0 COMMENT '总 Token（输入+输出）',
  `total_cost`     DECIMAL(12,6) NOT NULL DEFAULT 0 COMMENT '总成本（元）',
  `total_duration` INT           NOT NULL DEFAULT 0 COMMENT '总耗时（ms）',
  `satisfaction`   VARCHAR(20)   NULL COMMENT '满意度：positive/negative/NULL',
  `started_at`     DATETIME      NOT NULL COMMENT '开始时间',
  `ended_at`       DATETIME      NULL COMMENT '结束时间',
  `created_at`     DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at`     DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`),
  KEY `idx_conversations_agent` (`agent_id`),
  KEY `idx_conversations_user` (`user_id`),
  KEY `idx_conversations_status` (`status`),
  KEY `idx_conversations_satisfaction` (`satisfaction`),
  KEY `idx_conversations_started` (`started_at`),
  CONSTRAINT `fk_conversations_agent` FOREIGN KEY (`agent_id`) REFERENCES `agents` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_conversations_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB COMMENT='对话会话主表';

-- 会话轮次表
CREATE TABLE `conversation_turns` (
  `id`              BIGINT      NOT NULL AUTO_INCREMENT COMMENT '主键',
  `conversation_id` BIGINT      NOT NULL COMMENT '所属会话ID',
  `role`            VARCHAR(20) NOT NULL COMMENT '角色：user/assistant',
  `content`         TEXT        NOT NULL COMMENT '消息内容',
  `input_tokens`    INT         NOT NULL DEFAULT 0 COMMENT '输入 Token（assistant 轮，来自 Trace 汇总）',
  `output_tokens`   INT         NOT NULL DEFAULT 0 COMMENT '输出 Token',
  `total_duration`  INT         NOT NULL DEFAULT 0 COMMENT '轮次耗时（ms）',
  `model`           VARCHAR(100) NULL COMMENT '使用的模型标识（Trace 模型）',
  `created_at`      DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间（即轮次时间 timestamp）',
  `updated_at`      DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`),
  KEY `idx_turns_conversation` (`conversation_id`),
  CONSTRAINT `fk_turns_conversation` FOREIGN KEY (`conversation_id`) REFERENCES `conversations` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB COMMENT='对话轮次表';

-- 执行链路步骤表（Trace）
CREATE TABLE `turn_trace_steps` (
  `id`         BIGINT       NOT NULL AUTO_INCREMENT COMMENT '主键',
  `turn_id`    BIGINT       NOT NULL COMMENT '所属轮次ID',
  `step_index` INT          NOT NULL COMMENT '步骤顺序（0 起）',
  `type`       VARCHAR(30)  NOT NULL COMMENT '步骤类型：receive/retrieval/tool_call/prompt_build/llm_call/response',
  `name`       VARCHAR(100) NOT NULL COMMENT '步骤名称',
  `duration`   INT          NOT NULL DEFAULT 0 COMMENT '耗时（ms）',
  `detail`     JSON         NULL COMMENT '步骤详情（检索结果/工具入参出参/模型参数等）',
  `created_at` DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`),
  KEY `idx_trace_turn` (`turn_id`),
  CONSTRAINT `fk_trace_turn` FOREIGN KEY (`turn_id`) REFERENCES `conversation_turns` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB COMMENT='Trace 执行链路步骤表';

-- 会话标注表（一会话一标注）
CREATE TABLE `conversation_annotations` (
  `id`              BIGINT      NOT NULL AUTO_INCREMENT COMMENT '主键',
  `conversation_id` BIGINT      NOT NULL COMMENT '所属会话ID（1:1）',
  `rating`          INT         NOT NULL COMMENT '评分 1-5',
  `tags`            JSON        NULL COMMENT '标签数组',
  `notes`           TEXT        NULL COMMENT '备注',
  `annotated_by`    VARCHAR(100) NULL COMMENT '标注人用户名',
  `annotated_at`    DATETIME    NULL COMMENT '标注时间',
  `created_at`      DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at`      DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_annotations_conversation` (`conversation_id`),
  CONSTRAINT `fk_annotations_conversation` FOREIGN KEY (`conversation_id`) REFERENCES `conversations` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB COMMENT='会话标注表';

SET FOREIGN_KEY_CHECKS = 1;

-- ============================================================================
-- SQLite 差异说明（本地开发 chenguang.db 经 ORM/Alembic 生成，非本脚本）
-- ----------------------------------------------------------------------------
-- 1. 主键：MySQL BIGINT AUTO_INCREMENT；SQLite 仅 INTEGER PRIMARY KEY 才自增，
--    ORM 用 BigInteger().with_variant(Integer, "sqlite") 处理。
-- 2. JSON：MySQL 原生 JSON；SQLite 以 TEXT 存储（ORM JSON 类型自动落 TEXT）。
-- 3. 布尔：MySQL TINYINT(1)；SQLite INTEGER（0/1）。
-- 4. 外键：MySQL InnoDB 默认启用；SQLite 需 PRAGMA foreign_keys=ON 才强制执行
--    ON DELETE 动作，否则仅逻辑关联。
-- 5. 字符集/引擎/COMMENT：SQLite 无对应概念，DDL 由 Alembic 生成即可。
-- ============================================================================
