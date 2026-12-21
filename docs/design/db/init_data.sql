-- ============================================================================
-- 辰光 Agent 平台 · 数据库初始化数据脚本
-- 基线: docs/prd/PROJECT_SPEC_V3.md §5.2/§6.2 + init_data.py（演示数据同源）
-- ----------------------------------------------------------------------------
-- 执行顺序: 先执行 script.sql（建表），再执行本脚本。
-- 幂等性  : 全部种子语句可重复执行——
--            有唯一键的表用 INSERT IGNORE（重复键静默跳过）；
--            无唯一键的业务表用 INSERT ... SELECT ... WHERE NOT EXISTS，
--            判重条件为「显式 id 已存在 或 业务键已存在」（版本表按 id + 父 id 判重）。
-- 显式ID  : 为让外键引用确定，所有种子数据使用显式自增ID。
--            首次执行后 AUTO_INCREMENT 会自然对齐（种子ID连续）。
-- 适用范围: 面向全新空库。库中已有 V1/V2 存量数据（或已被业务写入）时，
--            种子可能因 id 被占用而被整条跳过（跳过后外键引用的演示数据会缺失），
--            此类库请改走 Alembic 迁移 + init_data.py（ORM 版，按业务键判重）。
-- 种子口令: admin / 123456（仅演示用，上线前必须更换）。spec §5.1 要求
--            init_data.py 把默认管理员口令一次性升级为不少于 8 位；本脚本保持
--            与存量演示账号一致，登录路径不校验口令长度，两条路径有意不同。
-- ============================================================================

USE `chenguang`;
SET NAMES utf8mb4;

-- ============================================================================
-- 一、用户（admin 超级管理员）
-- bcrypt($2b$, cost=12) of "123456"，与 init_data.py / 登录接口 10005 口径一致；
-- V3 迁移场景下由 init_data.py 幂等升级默认口令（≥8 位），本脚本为全新安装种子。
-- ============================================================================

INSERT IGNORE INTO `users`
  (`id`, `username`, `email`, `hashed_password`, `is_active`, `is_superuser`)
VALUES
  (1, 'admin', 'admin@example.com',
   '$2b$12$wsbrXn3xwxkGGmg.NtHlWu2TygyFk1RZqvhEYzZo6i2GNZwdkaYbe',
   1, 1);

-- ============================================================================
-- 二、角色（V3 四个内置角色，is_system=1 不可删除；错误码 35002）
-- ============================================================================

INSERT IGNORE INTO `roles` (`id`, `code`, `name`, `description`, `is_system`) VALUES
  (1, 'super_admin', '超级管理员', '拥有全部权限码（配合 is_superuser 双重保险）', 1),
  (2, 'admin',       '管理员',     '全部权限码（含 system:* 与 assistant:use）',    1),
  (3, 'operator',    '运营',       '业务模块 list/create/edit/test 等日常操作权限',  1),
  (4, 'viewer',      '只读用户',   '各模块只读（list）与数据分析查看',              1);

-- ============================================================================
-- 三、权限（33 个 V3 模块码 + 12 个遗留宽粒度码，遗留码 module=NULL 仅作展示）
-- ============================================================================

INSERT IGNORE INTO `permissions` (`id`, `code`, `name`, `description`, `module`) VALUES
  -- agent
  ( 1, 'agent:list',        '查看 Agent',  '', 'agent'),
  ( 2, 'agent:create',      '创建 Agent',  '', 'agent'),
  ( 3, 'agent:edit',        '编辑 Agent',  '', 'agent'),
  ( 4, 'agent:delete',      '删除 Agent',  '', 'agent'),
  ( 5, 'agent:test',        '测试 Agent',  '', 'agent'),
  ( 6, 'agent:publish',     '发布 Agent',  '', 'agent'),
  -- model
  ( 7, 'model:list',        '查看模型',    '', 'model'),
  ( 8, 'model:create',      '创建模型',    '', 'model'),
  ( 9, 'model:edit',        '编辑模型',    '', 'model'),
  (10, 'model:delete',      '删除模型',    '', 'model'),
  -- prompt
  (11, 'prompt:list',       '查看 Prompt', '', 'prompt'),
  (12, 'prompt:create',     '创建 Prompt', '', 'prompt'),
  (13, 'prompt:edit',       '编辑 Prompt', '', 'prompt'),
  (14, 'prompt:delete',     '删除 Prompt', '', 'prompt'),
  (15, 'prompt:publish',    '发布 Prompt', '', 'prompt'),
  -- knowledge
  (16, 'knowledge:list',     '查看知识库',  '', 'knowledge'),
  (17, 'knowledge:create',   '创建知识库',  '', 'knowledge'),
  (18, 'knowledge:edit',     '编辑知识库',  '', 'knowledge'),
  (19, 'knowledge:delete',   '删除知识库',  '', 'knowledge'),
  (20, 'knowledge:test',     '测试知识库',  '', 'knowledge'),
  -- tool
  (21, 'tool:list',         '查看工具',    '', 'tool'),
  (22, 'tool:create',       '创建工具',    '', 'tool'),
  (23, 'tool:edit',         '编辑工具',    '', 'tool'),
  (24, 'tool:delete',       '删除工具',    '', 'tool'),
  (25, 'tool:test',         '测试工具',    '', 'tool'),
  -- conversation / analytics / system / assistant
  (26, 'conversation:list',  '查看对话',    '', 'conversation'),
  (27, 'conversation:export','导出对话',    '', 'conversation'),
  (28, 'analytics:view',     '查看数据分析','', 'analytics'),
  (29, 'system:user:manage','用户管理',    '系统管理：用户增删改与重置密码', 'system'),
  (30, 'system:role:manage','角色管理',    '系统管理：角色与授权',         'system'),
  (31, 'system:permission:manage','权限管理','系统管理：权限码维护',      'system'),
  (32, 'system:audit:view',  '查看审计日志','系统管理：审计查询',         'system'),
  (33, 'assistant:use',      '使用智能助手','助手入口占位（§5.3）',       'assistant'),
  -- 遗留宽粒度码（V3 前种子；module=NULL，保留不删，前端标注「遗留码」，不参与拦截）
  (34, 'user:list',          '查看用户',   '遗留码', NULL),
  (35, 'user:create',        '创建用户',   '遗留码', NULL),
  (36, 'user:update',        '修改用户',   '遗留码', NULL),
  (37, 'user:delete',        '删除用户',   '遗留码', NULL),
  (38, 'role:list',          '查看角色',   '遗留码', NULL),
  (39, 'role:assign',        '分配角色',   '遗留码', NULL),
  (40, 'permission:list',    '查看权限',   '遗留码', NULL),
  (41, 'agent:*',            'Agent管理',  '遗留宽粒度码：Agent 增删改查与版本管理', NULL),
  (42, 'model:*',            '模型管理',   '遗留宽粒度码', NULL),
  (43, 'prompt:*',           'Prompt管理', '遗留宽粒度码', NULL),
  (44, 'knowledge:*',        '知识库管理', '遗留宽粒度码', NULL),
  (45, 'tool:*',             '工具管理',   '遗留宽粒度码', NULL);

-- ============================================================================
-- 四、角色-权限授权（V3 §5.2.4）
--   super_admin/admin = 全部 45 码；operator = 业务模块 list/create/edit/test
--   + conversation:list + analytics:view + assistant:use；viewer = 各模块 list
--   + conversation:list + analytics:view（不含 assistant:use）
-- 复合主键重复即跳过（INSERT IGNORE），幂等。
-- ============================================================================

-- super_admin (role_id=1)：全部权限码 1..45
INSERT IGNORE INTO `role_permissions` (`role_id`, `permission_id`) VALUES
  (1, 1),(1, 2),(1, 3),(1, 4),(1, 5),(1, 6),
  (1, 7),(1, 8),(1, 9),(1, 10),
  (1, 11),(1, 12),(1, 13),(1, 14),(1, 15),
  (1, 16),(1, 17),(1, 18),(1, 19),(1, 20),
  (1, 21),(1, 22),(1, 23),(1, 24),(1, 25),
  (1, 26),(1, 27),(1, 28),
  (1, 29),(1, 30),(1, 31),(1, 32),(1, 33),
  (1, 34),(1, 35),(1, 36),(1, 37),(1, 38),(1, 39),(1, 40),
  (1, 41),(1, 42),(1, 43),(1, 44),(1, 45);

-- admin (role_id=2)：全部权限码 1..45（含 system:* 与 assistant:use）
INSERT IGNORE INTO `role_permissions` (`role_id`, `permission_id`) VALUES
  (2, 1),(2, 2),(2, 3),(2, 4),(2, 5),(2, 6),
  (2, 7),(2, 8),(2, 9),(2, 10),
  (2, 11),(2, 12),(2, 13),(2, 14),(2, 15),
  (2, 16),(2, 17),(2, 18),(2, 19),(2, 20),
  (2, 21),(2, 22),(2, 23),(2, 24),(2, 25),
  (2, 26),(2, 27),(2, 28),
  (2, 29),(2, 30),(2, 31),(2, 32),(2, 33),
  (2, 34),(2, 35),(2, 36),(2, 37),(2, 38),(2, 39),(2, 40),
  (2, 41),(2, 42),(2, 43),(2, 44),(2, 45);

-- operator (role_id=3)：list/create/edit/test（无 delete/publish/system）
INSERT IGNORE INTO `role_permissions` (`role_id`, `permission_id`) VALUES
  (3, 1),(3, 2),(3, 3),(3, 5),          -- agent: list/create/edit/test
  (3, 7),(3, 8),(3, 9),                -- model: list/create/edit
  (3, 11),(3, 12),(3, 13),             -- prompt: list/create/edit
  (3, 16),(3, 17),(3, 18),(3, 20),     -- knowledge: list/create/edit/test
  (3, 21),(3, 22),(3, 23),(3, 25),     -- tool: list/create/edit/test
  (3, 26),(3, 28),(3, 33);             -- conversation:list, analytics:view, assistant:use

-- viewer (role_id=4)：各模块 list + conversation:list + analytics:view
INSERT IGNORE INTO `role_permissions` (`role_id`, `permission_id`) VALUES
  (4, 1),(4, 7),(4, 11),(4, 16),(4, 21),(4, 26),(4, 28);

-- ============================================================================
-- 五、用户-角色（admin → super_admin）
-- ============================================================================

INSERT IGNORE INTO `user_roles` (`user_id`, `role_id`) VALUES (1, 1);

-- ============================================================================
-- 六、模型供应商（5 个，公共资源；api_key 为演示占位符 sk-demo-*）
-- ============================================================================

INSERT INTO `model_providers`
  (`id`, `name`, `type`, `status`, `endpoint`, `api_key`, `description`)
SELECT 1, 'OpenAI', 'openai', 'connected', 'https://api.openai.com/v1', 'sk-demo-openai-key', 'OpenAI 官方 API，支持 GPT-4o 等模型'
WHERE NOT EXISTS (SELECT 1 FROM `model_providers` WHERE `id` = 1 OR `name` = 'OpenAI');

INSERT INTO `model_providers`
  (`id`, `name`, `type`, `status`, `endpoint`, `api_key`, `description`)
SELECT 2, 'Anthropic', 'anthropic', 'connected', 'https://api.anthropic.com', 'sk-ant-demo-key', 'Anthropic Claude 系列模型'
WHERE NOT EXISTS (SELECT 1 FROM `model_providers` WHERE `id` = 2 OR `name` = 'Anthropic');

INSERT INTO `model_providers`
  (`id`, `name`, `type`, `status`, `endpoint`, `api_key`, `description`)
SELECT 3, '阿里云通义千问', 'aliyun', 'connected', 'https://dashscope.aliyuncs.com/compatible-mode/v1', 'sk-demo-aliyun-key', '阿里云通义千问大模型服务'
WHERE NOT EXISTS (SELECT 1 FROM `model_providers` WHERE `id` = 3 OR `name` = '阿里云通义千问');

INSERT INTO `model_providers`
  (`id`, `name`, `type`, `status`, `endpoint`, `api_key`, `description`)
SELECT 4, '智谱AI', 'custom', 'connected', 'https://open.bigmodel.cn/api/paas/v4', 'sk-demo-zhipu-key', '智谱 AI GLM 系列模型'
WHERE NOT EXISTS (SELECT 1 FROM `model_providers` WHERE `id` = 4 OR `name` = '智谱AI');

INSERT INTO `model_providers`
  (`id`, `name`, `type`, `status`, `endpoint`, `api_key`, `description`)
SELECT 5, 'DeepSeek', 'custom', 'connected', 'https://api.deepseek.com', 'sk-demo-deepseek-key', '深度求索 DeepSeek 大模型'
WHERE NOT EXISTS (SELECT 1 FROM `model_providers` WHERE `id` = 5 OR `name` = 'DeepSeek');

-- ============================================================================
-- 七、大语言模型（10 个，created_by=1 → admin；model_id 唯一键去重）
-- 价格单位：美元 / 1K tokens（与 init_data.py 一致）
-- ============================================================================

INSERT IGNORE INTO `models`
  (`id`, `name`, `model_id`, `provider_id`, `capabilities`, `context_length`,
   `status`, `input_price`, `output_price`, `currency`, `is_default`, `description`, `created_by`)
VALUES
  ( 1, 'GPT-4o',             'gpt-4o',                      1, 'function_call,vision,streaming', 128000, 'available', 5.000000, 15.000000, 'USD', 1, 'OpenAI 旗舰多模态模型，支持视觉与工具调用', 1),
  ( 2, 'GPT-4o Mini',        'gpt-4o-mini',                   1, 'function_call,streaming',        128000, 'available', 0.150000,  0.600000, 'USD', 0, '轻量高效，适合日常对话与简单任务',         1),
  ( 3, 'Claude 3.5 Sonnet', 'claude-3-5-sonnet-20241022',   2, 'function_call,streaming',        200000, 'available', 3.000000, 15.000000, 'USD', 0, 'Anthropic 新一代主力模型，长上下文表现优秀', 1),
  ( 4, 'Claude 3.5 Haiku',  'claude-3-5-haiku-20241022',    2, 'streaming',                      200000, 'available', 0.800000,  4.000000, 'USD', 0, 'Anthropic 轻量快速模型',                   1),
  ( 5, '通义千问 Qwen-Max',  'qwen-max',                      3, 'function_call,streaming',         32000, 'available', 0.800000,  2.000000, 'USD', 0, '阿里云旗舰推理模型',                       1),
  ( 6, '通义千问 Qwen-Plus', 'qwen-plus',                     3, 'function_call,streaming',        128000, 'available', 0.280000,  0.920000, 'USD', 0, '通义千问高性价比模型',                     1),
  ( 7, '智谱 GLM-4',         'glm-4',                         4, 'function_call,streaming',        128000, 'available', 1.000000,  1.000000, 'USD', 0, '智谱 AI 通用大模型',                       1),
  ( 8, '智谱 GLM-4-Flash',   'glm-4-flash',                   4, 'streaming',                      128000, 'available', 0.050000,  0.050000, 'USD', 0, '智谱免费轻量模型',                         1),
  ( 9, 'DeepSeek Chat',      'deepseek-chat',                 5, 'function_call,streaming',         64000, 'available', 0.050000,  0.280000, 'USD', 0, 'DeepSeek 通用对话模型',                    1),
  (10, 'DeepSeek Coder',     'deepseek-coder',                5, 'function_call,streaming',        128000, 'available', 0.140000,  0.280000, 'USD', 0, 'DeepSeek 代码生成专用模型',                1);

-- ============================================================================
-- 八、Prompt（4 个 + 4 个版本）
-- ============================================================================

INSERT INTO `prompts`
  (`id`, `name`, `description`, `category`, `tags`, `content`, `variables`, `version`, `status`, `created_by`)
SELECT 1, '智能客服助手', '通用智能客服系统提示词', 'customer_service',
  '["客服", "问答", "通用"]',
  '你是一位专业、耐心的智能客服助手。\n请遵循以下原则：\n1. 始终使用礼貌、友好的语气回复用户。\n2. 当不确定答案时，诚实告知并建议联系人工客服。\n3. 优先使用知识库中的信息回答，不要编造事实。\n4. 回复简洁明了，避免长篇大论。\n\n用户问题：{{question}}',
  '[{"name": "question", "description": "用户提出的问题", "type": "string"}]',
  'v1.0', 'published', 1
WHERE NOT EXISTS (SELECT 1 FROM `prompts` WHERE `id` = 1 OR `name` = '智能客服助手');

INSERT INTO `prompts`
  (`id`, `name`, `description`, `category`, `tags`, `content`, `variables`, `version`, `status`, `created_by`)
SELECT 2, '代码审查专家', '对代码进行专业审查并给出改进建议', 'development',
  '["代码", "审查", "开发"]',
  '你是一位资深代码审查专家。请对以下代码进行审查：\n\n代码：\n```{{language}}\n{{code}}\n```\n\n请从以下维度分析：\n1. 正确性：是否存在逻辑错误或边界问题\n2. 性能：是否有可优化的空间\n3. 安全性：是否存在潜在安全隐患\n4. 可读性：命名、结构是否清晰\n5. 给出具体改进建议',
  '[{"name": "language", "description": "编程语言", "type": "string"}, {"name": "code", "description": "待审查的代码", "type": "text"}]',
  'v1.0', 'published', 1
WHERE NOT EXISTS (SELECT 1 FROM `prompts` WHERE `id` = 2 OR `name` = '代码审查专家');

INSERT INTO `prompts`
  (`id`, `name`, `description`, `category`, `tags`, `content`, `variables`, `version`, `status`, `created_by`)
SELECT 3, '文案润色助手', '润色和优化中文文案', 'writing',
  '["文案", "润色", "中文"]',
  '你是一位资深中文文案编辑。请对以下文案进行润色优化：\n\n原文：\n{{text}}\n\n要求：\n- 保持原意不变\n- 语言更流畅、专业\n- 突出核心卖点\n- 控制在 {{max_length}} 字以内',
  '[{"name": "text", "description": "原始文案", "type": "text"}, {"name": "max_length", "description": "最大字数", "type": "number"}]',
  'v1.0', 'published', 1
WHERE NOT EXISTS (SELECT 1 FROM `prompts` WHERE `id` = 3 OR `name` = '文案润色助手');

INSERT INTO `prompts`
  (`id`, `name`, `description`, `category`, `tags`, `content`, `variables`, `version`, `status`, `created_by`)
SELECT 4, '多语言翻译', '将文本翻译为指定语言', 'translation',
  '["翻译", "多语言"]',
  '你是一位专业翻译。请将以下文本翻译为 {{target_language}}。\n要求：\n- 准确传达原意\n- 符合目标语言表达习惯\n- 保留专业术语\n\n原文：\n{{text}}',
  '[{"name": "target_language", "description": "目标语言", "type": "string"}, {"name": "text", "description": "待翻译文本", "type": "text"}]',
  'v1.0', 'draft', 1
WHERE NOT EXISTS (SELECT 1 FROM `prompts` WHERE `id` = 4 OR `name` = '多语言翻译');

INSERT INTO `prompt_versions`
  (`id`, `prompt_id`, `version`, `content`, `changelog`, `is_current`, `published_by`, `published_at`)
SELECT 1, 1, 'v1.0', (SELECT `content` FROM `prompts` WHERE `id` = 1), '初始版本', 1, 'admin', NOW()
WHERE NOT EXISTS (SELECT 1 FROM `prompt_versions` WHERE `id` = 1 OR (`prompt_id` = 1 AND `version` = 'v1.0'));

INSERT INTO `prompt_versions`
  (`id`, `prompt_id`, `version`, `content`, `changelog`, `is_current`, `published_by`, `published_at`)
SELECT 2, 2, 'v1.0', (SELECT `content` FROM `prompts` WHERE `id` = 2), '初始版本', 1, 'admin', NOW()
WHERE NOT EXISTS (SELECT 1 FROM `prompt_versions` WHERE `id` = 2 OR (`prompt_id` = 2 AND `version` = 'v1.0'));

INSERT INTO `prompt_versions`
  (`id`, `prompt_id`, `version`, `content`, `changelog`, `is_current`, `published_by`, `published_at`)
SELECT 3, 3, 'v1.0', (SELECT `content` FROM `prompts` WHERE `id` = 3), '初始版本', 1, 'admin', NOW()
WHERE NOT EXISTS (SELECT 1 FROM `prompt_versions` WHERE `id` = 3 OR (`prompt_id` = 3 AND `version` = 'v1.0'));

INSERT INTO `prompt_versions`
  (`id`, `prompt_id`, `version`, `content`, `changelog`, `is_current`, `published_by`, `published_at`)
SELECT 4, 4, 'v1.0', (SELECT `content` FROM `prompts` WHERE `id` = 4), '初始版本', 1, 'admin', NOW()
WHERE NOT EXISTS (SELECT 1 FROM `prompt_versions` WHERE `id` = 4 OR (`prompt_id` = 4 AND `version` = 'v1.0'));

-- ============================================================================
-- 九、知识库（3 个）+ 文档（4 个）+ 分段（8 条）
-- ============================================================================

INSERT INTO `knowledge_bases`
  (`id`, `name`, `description`, `status`, `document_count`, `segment_count`,
   `embedding_model`, `chunk_method`, `chunk_size`, `chunk_overlap`,
   `retrieval_strategy`, `top_k`, `similarity_threshold`, `created_by`)
SELECT 1, '产品帮助中心', '产品使用文档、常见问题与操作指南', 'ready', 2, 4,
  'text-embedding-ada-002', 'paragraph', 500, 50, 'hybrid', 5, 0.7, 1
WHERE NOT EXISTS (SELECT 1 FROM `knowledge_bases` WHERE `id` = 1 OR `name` = '产品帮助中心');

INSERT INTO `knowledge_bases`
  (`id`, `name`, `description`, `status`, `document_count`, `segment_count`,
   `embedding_model`, `chunk_method`, `chunk_size`, `chunk_overlap`,
   `retrieval_strategy`, `top_k`, `similarity_threshold`, `created_by`)
SELECT 2, '公司规章制度', '公司内部制度、考勤、报销等规范文档', 'ready', 1, 2,
  'text-embedding-ada-002', 'fixed', 500, 50, 'vector', 3, 0.75, 1
WHERE NOT EXISTS (SELECT 1 FROM `knowledge_bases` WHERE `id` = 2 OR `name` = '公司规章制度');

INSERT INTO `knowledge_bases`
  (`id`, `name`, `description`, `status`, `document_count`, `segment_count`,
   `embedding_model`, `chunk_method`, `chunk_size`, `chunk_overlap`,
   `retrieval_strategy`, `top_k`, `similarity_threshold`, `created_by`)
SELECT 3, '技术知识库', '研发团队技术文档、架构设计与最佳实践', 'indexing', 1, 2,
  'text-embedding-ada-002', 'sentence', 300, 30, 'hybrid', 5, 0.7, 1
WHERE NOT EXISTS (SELECT 1 FROM `knowledge_bases` WHERE `id` = 3 OR `name` = '技术知识库');

-- 文档（file_size 展示字符串；minio_path 按 <kb_id>/<文件名> 约定）
INSERT INTO `documents`
  (`id`, `knowledge_base_id`, `file_name`, `file_type`, `file_size`, `minio_path`, `status`, `segment_count`, `word_count`, `uploaded_by`, `processed_at`)
SELECT 1, 1, '快速入门指南.md', 'md', '4.2 KB', '1/快速入门指南.md', 'completed', 2, 320, 'admin', NOW()
WHERE NOT EXISTS (SELECT 1 FROM `documents` WHERE `id` = 1 OR `file_name` = '快速入门指南.md');

INSERT INTO `documents`
  (`id`, `knowledge_base_id`, `file_name`, `file_type`, `file_size`, `minio_path`, `status`, `segment_count`, `word_count`, `uploaded_by`, `processed_at`)
SELECT 2, 1, '常见问题FAQ.md', 'md', '2.8 KB', '1/常见问题FAQ.md', 'completed', 2, 280, 'admin', NOW()
WHERE NOT EXISTS (SELECT 1 FROM `documents` WHERE `id` = 2 OR `file_name` = '常见问题FAQ.md');

INSERT INTO `documents`
  (`id`, `knowledge_base_id`, `file_name`, `file_type`, `file_size`, `minio_path`, `status`, `segment_count`, `word_count`, `uploaded_by`, `processed_at`)
SELECT 3, 2, '员工考勤制度.pdf', 'pdf', '156 KB', '2/员工考勤制度.pdf', 'completed', 2, 410, 'admin', NOW()
WHERE NOT EXISTS (SELECT 1 FROM `documents` WHERE `id` = 3 OR `file_name` = '员工考勤制度.pdf');

INSERT INTO `documents`
  (`id`, `knowledge_base_id`, `file_name`, `file_type`, `file_size`, `minio_path`, `status`, `segment_count`, `word_count`, `uploaded_by`, `processed_at`)
SELECT 4, 3, '后端架构设计.md', 'md', '6.5 KB', '3/后端架构设计.md', 'completed', 2, 580, 'admin', NOW()
WHERE NOT EXISTS (SELECT 1 FROM `documents` WHERE `id` = 4 OR `file_name` = '后端架构设计.md');

-- 分段（word_count/token_count 用 CHAR_LENGTH 推导，与内容一致；hit_count 演示值）
INSERT INTO `segments`
  (`id`, `knowledge_base_id`, `document_id`, `position`, `content`, `word_count`, `token_count`, `hit_count`)
SELECT 1, 1, 1, 1,
  '辰光Agent平台是一个一站式 AI Agent 管理平台，支持模型管理、Prompt 编排、知识库 RAG、工具调用和 Agent 版本发布。登录后，管理员可在左侧导航栏进入各模块。',
  CHAR_LENGTH('辰光Agent平台是一个一站式 AI Agent 管理平台，支持模型管理、Prompt 编排、知识库 RAG、工具调用和 Agent 版本发布。登录后，管理员可在左侧导航栏进入各模块。'),
  CEIL(CHAR_LENGTH('辰光Agent平台是一个一站式 AI Agent 管理平台，支持模型管理、Prompt 编排、知识库 RAG、工具调用和 Agent 版本发布。登录后，管理员可在左侧导航栏进入各模块。') / 2),
  7
WHERE NOT EXISTS (SELECT 1 FROM `segments` WHERE `id` = 1);

INSERT INTO `segments`
  (`id`, `knowledge_base_id`, `document_id`, `position`, `content`, `word_count`, `token_count`, `hit_count`)
SELECT 2, 1, 1, 2,
  '快速创建第一个 Agent：进入「Agent 管理」点击「新建」，填写名称、选择绑定模型和知识库，配置系统提示词后保存即可。发布版本后可在对话测试中体验效果。',
  CHAR_LENGTH('快速创建第一个 Agent：进入「Agent 管理」点击「新建」，填写名称、选择绑定模型和知识库，配置系统提示词后保存即可。发布版本后可在对话测试中体验效果。'),
  CEIL(CHAR_LENGTH('快速创建第一个 Agent：进入「Agent 管理」点击「新建」，填写名称、选择绑定模型和知识库，配置系统提示词后保存即可。发布版本后可在对话测试中体验效果。') / 2),
  4
WHERE NOT EXISTS (SELECT 1 FROM `segments` WHERE `id` = 2);

INSERT INTO `segments`
  (`id`, `knowledge_base_id`, `document_id`, `position`, `content`, `word_count`, `token_count`, `hit_count`)
SELECT 3, 1, 2, 1,
  '如何重置密码？管理员可在「用户管理」中对指定用户执行重置密码操作，重置后密码为 123456，建议用户首次登录后修改。',
  CHAR_LENGTH('如何重置密码？管理员可在「用户管理」中对指定用户执行重置密码操作，重置后密码为 123456，建议用户首次登录后修改。'),
  CEIL(CHAR_LENGTH('如何重置密码？管理员可在「用户管理」中对指定用户执行重置密码操作，重置后密码为 123456，建议用户首次登录后修改。') / 2),
  7
WHERE NOT EXISTS (SELECT 1 FROM `segments` WHERE `id` = 3);

INSERT INTO `segments`
  (`id`, `knowledge_base_id`, `document_id`, `position`, `content`, `word_count`, `token_count`, `hit_count`)
SELECT 4, 1, 2, 2,
  '知识库支持哪些文件格式？目前支持 TXT、Markdown、PDF、DOCX、HTML、CSV 六种格式，单个文件建议不超过 10MB。',
  CHAR_LENGTH('知识库支持哪些文件格式？目前支持 TXT、Markdown、PDF、DOCX、HTML、CSV 六种格式，单个文件建议不超过 10MB。'),
  CEIL(CHAR_LENGTH('知识库支持哪些文件格式？目前支持 TXT、Markdown、PDF、DOCX、HTML、CSV 六种格式，单个文件建议不超过 10MB。') / 2),
  4
WHERE NOT EXISTS (SELECT 1 FROM `segments` WHERE `id` = 4);

INSERT INTO `segments`
  (`id`, `knowledge_base_id`, `document_id`, `position`, `content`, `word_count`, `token_count`, `hit_count`)
SELECT 5, 2, 3, 1,
  '公司实行标准工时制，工作日为周一至周五，上午 9:00 至下午 18:00，午休 12:00-13:30。迟到 30 分钟以内扣半天年假，超过 30 分钟计旷工半天。',
  CHAR_LENGTH('公司实行标准工时制，工作日为周一至周五，上午 9:00 至下午 18:00，午休 12:00-13:30。迟到 30 分钟以内扣半天年假，超过 30 分钟计旷工半天。'),
  CEIL(CHAR_LENGTH('公司实行标准工时制，工作日为周一至周五，上午 9:00 至下午 18:00，午休 12:00-13:30。迟到 30 分钟以内扣半天年假，超过 30 分钟计旷工半天。') / 2),
  7
WHERE NOT EXISTS (SELECT 1 FROM `segments` WHERE `id` = 5);

INSERT INTO `segments`
  (`id`, `knowledge_base_id`, `document_id`, `position`, `content`, `word_count`, `token_count`, `hit_count`)
SELECT 6, 2, 3, 2,
  '报销流程：员工在 OA 系统提交报销单，附发票原件照片，经部门主管审批后转交财务复核，一般 5 个工作日内到账。单次报销超过 5000 元需总监加签。',
  CHAR_LENGTH('报销流程：员工在 OA 系统提交报销单，附发票原件照片，经部门主管审批后转交财务复核，一般 5 个工作日内到账。单次报销超过 5000 元需总监加签。'),
  CEIL(CHAR_LENGTH('报销流程：员工在 OA 系统提交报销单，附发票原件照片，经部门主管审批后转交财务复核，一般 5 个工作日内到账。单次报销超过 5000 元需总监加签。') / 2),
  4
WHERE NOT EXISTS (SELECT 1 FROM `segments` WHERE `id` = 6);

INSERT INTO `segments`
  (`id`, `knowledge_base_id`, `document_id`, `position`, `content`, `word_count`, `token_count`, `hit_count`)
SELECT 7, 3, 4, 1,
  '后端采用 FastAPI + SQLAlchemy 2.0 异步架构，按模块划分 model/schema/repository/service/api 五层结构。数据库支持 MySQL 8.4，缓存使用 Redis，对象存储使用 MinIO。',
  CHAR_LENGTH('后端采用 FastAPI + SQLAlchemy 2.0 异步架构，按模块划分 model/schema/repository/service/api 五层结构。数据库支持 MySQL 8.4，缓存使用 Redis，对象存储使用 MinIO。'),
  CEIL(CHAR_LENGTH('后端采用 FastAPI + SQLAlchemy 2.0 异步架构，按模块划分 model/schema/repository/service/api 五层结构。数据库支持 MySQL 8.4，缓存使用 Redis，对象存储使用 MinIO。') / 2),
  7
WHERE NOT EXISTS (SELECT 1 FROM `segments` WHERE `id` = 7);

INSERT INTO `segments`
  (`id`, `knowledge_base_id`, `document_id`, `position`, `content`, `word_count`, `token_count`, `hit_count`)
SELECT 8, 3, 4, 2,
  '认证采用 JWT Bearer Token，登录态与验证码存储于 Redis。接口统一返回 ResponseSchema 结构 {code, message, data}，业务异常通过 BizException 抛出。',
  CHAR_LENGTH('认证采用 JWT Bearer Token，登录态与验证码存储于 Redis。接口统一返回 ResponseSchema 结构 {code, message, data}，业务异常通过 BizException 抛出。'),
  CEIL(CHAR_LENGTH('认证采用 JWT Bearer Token，登录态与验证码存储于 Redis。接口统一返回 ResponseSchema 结构 {code, message, data}，业务异常通过 BizException 抛出。') / 2),
  4
WHERE NOT EXISTS (SELECT 1 FROM `segments` WHERE `id` = 8);

-- ============================================================================
-- 十、工具（4 个，name 唯一键去重）
-- ============================================================================

INSERT IGNORE INTO `tools`
  (`id`, `name`, `description`, `type`, `status`, `config`, `function_definition`, `call_count_7d`, `success_rate`, `avg_latency`, `created_by`)
VALUES
  (1, '天气查询', '查询指定城市的实时天气信息', 'http_api', 'enabled',
   '{"method": "GET", "url": "https://api.weather.example.com/current", "headers": {"X-API-Key": "demo-key"}}',
   '{"name": "get_weather", "description": "查询指定城市的天气", "parameters": {"type": "object", "properties": {"city": {"type": "string", "description": "城市名称，如 北京"}}, "required": ["city"]}}',
   128, 98.50, 230, 1),
  (2, '网络搜索', '调用搜索引擎获取最新信息', 'http_api', 'enabled',
   '{"method": "POST", "url": "https://api.search.example.com/v1/search"}',
   '{"name": "web_search", "description": "搜索互联网信息", "parameters": {"type": "object", "properties": {"query": {"type": "string", "description": "搜索关键词"}, "num": {"type": "integer", "description": "返回结果数", "default": 5}}, "required": ["query"]}}',
   356, 95.20, 480, 1),
  (3, '计算器', '执行数学表达式计算', 'builtin', 'enabled',
   '{"precision": 10}',
   '{"name": "calculator", "description": "计算数学表达式", "parameters": {"type": "object", "properties": {"expression": {"type": "string", "description": "数学表达式，如 2+3*4"}}, "required": ["expression"]}}',
   89, 99.80, 12, 1),
  (4, '代码执行器', '在沙箱环境中执行 Python 代码并返回结果', 'builtin', 'disabled',
   '{"timeout": 30, "memory_limit": "512M"}',
   '{"name": "run_code", "description": "执行 Python 代码", "parameters": {"type": "object", "properties": {"code": {"type": "string", "description": "Python 代码"}}, "required": ["code"]}}',
   0, 0.00, 0, 1);

-- ============================================================================
-- 十一、Agent（4 个）+ Agent 版本（4 个）
--   model_id 映射（对应 init_data.py model_idx 顺序 → 显式模型ID）：
--   0→1(GPT-4o)  8→9(DeepSeek Coder)  5→6(Qwen-Plus)  2→3(Claude 3.5 Sonnet)
-- ============================================================================

INSERT INTO `agents`
  (`id`, `name`, `description`, `type`, `status`, `model_id`, `config`, `success_rate`, `call_count_7d`, `version`, `created_by`)
SELECT 1, '智能客服助手', '基于知识库的智能客服，回答产品使用问题', 'conversation', 'active', 1,
  '{"system_prompt": "你是辰光Agent平台的智能客服助手，请基于知识库回答用户问题。", "temperature": 0.7, "max_tokens": 2048, "knowledge_base": "产品帮助中心"}',
  96.80, 1240, 'v1.2', 1
WHERE NOT EXISTS (SELECT 1 FROM `agents` WHERE `id` = 1 OR `name` = '智能客服助手');

INSERT INTO `agents`
  (`id`, `name`, `description`, `type`, `status`, `model_id`, `config`, `success_rate`, `call_count_7d`, `version`, `created_by`)
SELECT 2, '代码审查助手', '自动审查代码质量并给出改进建议', 'analysis', 'active', 9,
  '{"system_prompt": "你是资深代码审查专家，从正确性、性能、安全、可读性维度审查代码。", "temperature": 0.3, "max_tokens": 4096}',
  92.30, 568, 'v1.0', 1
WHERE NOT EXISTS (SELECT 1 FROM `agents` WHERE `id` = 2 OR `name` = '代码审查助手');

INSERT INTO `agents`
  (`id`, `name`, `description`, `type`, `status`, `model_id`, `config`, `success_rate`, `call_count_7d`, `version`, `created_by`)
SELECT 3, '营销文案生成器', '根据产品信息生成营销推广文案', 'creative', 'active', 6,
  '{"system_prompt": "你是资深营销文案编辑，擅长撰写吸引人的产品推广文案。", "temperature": 0.9, "max_tokens": 1500}',
  88.50, 320, 'v1.1', 1
WHERE NOT EXISTS (SELECT 1 FROM `agents` WHERE `id` = 3 OR `name` = '营销文案生成器');

INSERT INTO `agents`
  (`id`, `name`, `description`, `type`, `status`, `model_id`, `config`, `success_rate`, `call_count_7d`, `version`, `created_by`)
SELECT 4, '数据分析助手', '帮助分析数据并生成可视化报告建议', 'analysis', 'draft', 3,
  '{"system_prompt": "你是数据分析专家，能够解读数据并给出业务洞察。", "temperature": 0.5, "max_tokens": 3000}',
  0.00, 0, 'v0.1', 1
WHERE NOT EXISTS (SELECT 1 FROM `agents` WHERE `id` = 4 OR `name` = '数据分析助手');

INSERT INTO `agent_versions`
  (`id`, `agent_id`, `version`, `config`, `changelog`, `is_current`, `published_by`, `published_at`)
SELECT 1, 1, 'v1.2',
  '{"system_prompt": "你是辰光Agent平台的智能客服助手，请基于知识库回答用户问题。", "temperature": 0.7, "max_tokens": 2048, "knowledge_base": "产品帮助中心"}',
  '初始发布版本', 1, 'admin', NOW()
WHERE NOT EXISTS (SELECT 1 FROM `agent_versions` WHERE `id` = 1 OR (`agent_id` = 1 AND `version` = 'v1.2'));

INSERT INTO `agent_versions`
  (`id`, `agent_id`, `version`, `config`, `changelog`, `is_current`, `published_by`, `published_at`)
SELECT 2, 2, 'v1.0',
  '{"system_prompt": "你是资深代码审查专家，从正确性、性能、安全、可读性维度审查代码。", "temperature": 0.3, "max_tokens": 4096}',
  '初始发布版本', 1, 'admin', NOW()
WHERE NOT EXISTS (SELECT 1 FROM `agent_versions` WHERE `id` = 2 OR (`agent_id` = 2 AND `version` = 'v1.0'));

INSERT INTO `agent_versions`
  (`id`, `agent_id`, `version`, `config`, `changelog`, `is_current`, `published_by`, `published_at`)
SELECT 3, 3, 'v1.1',
  '{"system_prompt": "你是资深营销文案编辑，擅长撰写吸引人的产品推广文案。", "temperature": 0.9, "max_tokens": 1500}',
  '初始发布版本', 1, 'admin', NOW()
WHERE NOT EXISTS (SELECT 1 FROM `agent_versions` WHERE `id` = 3 OR (`agent_id` = 3 AND `version` = 'v1.1'));

INSERT INTO `agent_versions`
  (`id`, `agent_id`, `version`, `config`, `changelog`, `is_current`, `published_by`, `published_at`)
SELECT 4, 4, 'v0.1',
  '{"system_prompt": "你是数据分析专家，能够解读数据并给出业务洞察。", "temperature": 0.5, "max_tokens": 3000}',
  '初始发布版本', 1, 'admin', NOW()
WHERE NOT EXISTS (SELECT 1 FROM `agent_versions` WHERE `id` = 4 OR (`agent_id` = 4 AND `version` = 'v0.1'));

-- ============================================================================
-- 数据核对（执行后可用）
--   用户 1 / 角色 4 / 权限 45 / user_roles 1 / role_permissions 118
--   （super_admin 45 + admin 45 + operator 21 + viewer 7）
--   供应商 5 / 模型 10 / Prompt 4(+4 版本) / 知识库 3 / 文档 4 / 分段 8
--   工具 4 / Agent 4(+4 版本)
-- ============================================================================
