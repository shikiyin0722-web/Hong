/* ============================================================
   辰光 Agent 平台 · UI 原型 — 模拟数据（Mock）
   说明：原型为纯静态演示，数据集中在此；页面脚本按需取用。
   ============================================================ */

const MOCK = {

  /* ---------- 用户 / 会话 ---------- */
  currentUser: {
    name: 'admin',
    displayName: '系统管理员',
    roles: ['super_admin', 'admin'],
    roleLabel: '超级管理员',
    initial: 'A',
  },
  users: [
    { username: 'admin', email: 'admin@chenguang.ai', roles: ['super_admin', 'admin'], superuser: true, active: true, lastLogin: '今天 09:12', createdAt: '2026-03-01' },
    { username: 'ops_li', email: 'ops.li@chenguang.ai', roles: ['operator'], superuser: false, active: true, lastLogin: '今天 08:47', createdAt: '2026-04-12' },
    { username: 'analyst_wang', email: 'wang@chenguang.ai', roles: ['operator', 'viewer'], superuser: false, active: true, lastLogin: '昨天 18:20', createdAt: '2026-05-08' },
    { username: 'audit_chen', email: 'chen@chenguang.ai', roles: ['viewer'], superuser: false, active: true, lastLogin: '3 天前', createdAt: '2026-06-21' },
    { username: 'dev_zhao', email: 'zhao@chenguang.ai', roles: ['admin'], superuser: false, active: false, lastLogin: '2026-11-30', createdAt: '2026-07-02' },
  ],

  /* ---------- Agent ---------- */
  agents: [
    { id: 1, name: '智能客服助手', type: '对话型', model: 'gpt-4o', status: 'active', success: 98.2, latency: '320ms', calls: 3204, owner: 'admin', kb: '客服知识库', updatedAt: '今天 14:20' },
    { id: 2, name: '数据分析员', type: '分析型', model: 'deepseek-chat', status: 'active', success: 96.0, latency: '860ms', calls: 2108, owner: 'ops_li', kb: '数据字典库', updatedAt: '今天 11:02' },
    { id: 3, name: '合同审查助手', type: '工作流', model: 'claude-sonnet', status: 'error', success: 91.4, latency: '1.2s', calls: 642, owner: 'admin', kb: '法务合同库', updatedAt: '昨天 16:40' },
    { id: 4, name: '运营文案生成器', type: '创作型', model: 'gemini-pro', status: 'inactive', success: 99.1, latency: '540ms', calls: 1480, owner: 'ops_li', kb: '—', updatedAt: '3 天前' },
    { id: 5, name: '代码评审专家', type: '专业型', model: 'gpt-4o', status: 'active', success: 94.7, latency: '2.4s', calls: 388, owner: 'dev_zhao', kb: '工程规范库', updatedAt: '今天 09:31' },
    { id: 6, name: '会议纪要助手', type: '对话型', model: 'deepseek-chat', status: 'draft', success: 0, latency: '—', calls: 0, owner: 'admin', kb: '—', updatedAt: '今天 08:15' },
  ],
  agentVersions: [
    { agent: '智能客服助手', version: 'v3', note: '优化回答风格，新增拒答兜底', publisher: 'admin', time: '今天 14:20', current: true },
    { agent: '智能客服助手', version: 'v2', note: '增加知识库检索与引用', publisher: 'admin', time: '昨天 10:05', current: false },
    { agent: '智能客服助手', version: 'v1', note: '初始版本', publisher: 'admin', time: '3 天前', current: false },
  ],

  /* ---------- 模型 / 供应商 ---------- */
  providers: [
    { name: 'OpenAI', type: 'openai', status: 'connected', models: 4, owner: '公共', updatedAt: '今天 09:00' },
    { name: '阿里云百炼', type: 'aliyun', status: 'connected', models: 3, owner: '公共', updatedAt: '昨天 17:30' },
    { name: 'Anthropic', type: 'anthropic', status: 'connected', models: 1, owner: '公共', updatedAt: '昨天 15:10' },
    { name: 'DeepSeek', type: 'custom', status: 'error', models: 2, owner: '公共', updatedAt: '今天 07:55' },
    { name: '本地 vLLM', type: 'local', status: 'connected', models: 2, owner: '公共', updatedAt: '5 天前' },
  ],
  models: [
    { name: 'gpt-4o', provider: 'OpenAI', ctx: 128000, in: '2.50', out: '10.00', currency: 'USD', cap: '对话 / 推理', status: 'available', owner: 'admin', isDefault: false },
    { name: 'gpt-4o-mini', provider: 'OpenAI', ctx: 128000, in: '0.15', out: '0.60', currency: 'USD', cap: '对话', status: 'available', owner: 'admin', isDefault: true },
    { name: 'claude-sonnet', provider: 'Anthropic', ctx: 200000, in: '3.00', out: '15.00', currency: 'USD', cap: '对话 / 长文', status: 'available', owner: 'admin', isDefault: false },
    { name: 'deepseek-chat', provider: 'DeepSeek', ctx: 64000, in: '0.30', out: '0.80', currency: 'USD', cap: '对话 / 代码', status: 'available', owner: 'ops_li', isDefault: false },
    { name: 'deepseek-reasoner', provider: 'DeepSeek', ctx: 64000, in: '1.20', out: '3.60', currency: 'USD', cap: '推理', status: 'disabled', owner: 'ops_li', isDefault: false },
  ],

  /* ---------- Prompt ---------- */
  prompts: [
    { id: 1, name: '客服开场白模板', category: '对话引导', tags: ['客服', '开场'], status: 'published', version: 'v5', owner: 'admin', updatedAt: '今天 13:10' },
    { id: 2, name: 'SQL 生成提示词', category: '数据分析', tags: ['SQL', 'BI'], status: 'published', version: 'v3', owner: 'ops_li', updatedAt: '昨天 15:44' },
    { id: 3, name: '合同风险摘要', category: '专业文档', tags: ['法务'], status: 'draft', version: 'v1', owner: 'admin', updatedAt: '今天 10:22' },
    { id: 4, name: '多轮对话记忆压缩', category: '系统级', tags: ['记忆', 'token'], status: 'published', version: 'v7', owner: 'dev_zhao', updatedAt: '4 天前' },
  ],

  /* ---------- 知识库 ---------- */
  knowledge: [
    { id: 1, name: '客服知识库', status: 'ready', docs: 46, segments: 1280, hits: 3204, model: 'text-embedding-3', owner: 'admin' },
    { id: 2, name: '数据字典库', status: 'ready', docs: 18, segments: 460, hits: 902, model: 'bge-large-zh', owner: 'ops_li' },
    { id: 3, name: '法务合同库', status: 'indexing', docs: 12, segments: 0, hits: 0, model: 'text-embedding-3', owner: 'admin' },
    { id: 4, name: '工程规范库', status: 'error', docs: 8, segments: 210, hits: 12, model: 'bge-large-zh', owner: 'dev_zhao' },
  ],
  knowledgeDocs: [
    { name: 'FAQ_常见问题.pdf', type: 'pdf', size: '1.2MB', status: 'completed', segments: 42, wordCount: 38210, uploaded: '2026-12-15' },
    { name: '客服话术手册.docx', type: 'docx', size: '3.4MB', status: 'completed', segments: 96, wordCount: 45230, uploaded: '2026-12-15' },
    { name: '退款政策_2026Q4.pdf', type: 'pdf', size: '420KB', status: 'processing', segments: 0, wordCount: 0, uploaded: '今天 11:20' },
    { name: '旧版政策.txt', type: 'txt', size: '80KB', status: 'failed', segments: 0, wordCount: 0, uploaded: '2026-12-14' },
  ],

  /* ---------- 工具 ---------- */
  tools: [
    { name: '订单查询', type: 'http_api', desc: '查询订单状态与物流', status: 'enabled', calls: 1860, success: 99.2, latency: '180ms' },
    { name: '天气服务', type: 'builtin', desc: '城市天气与预警', status: 'enabled', calls: 320, success: 100.0, latency: '60ms' },
    { name: '数据仓库查询', type: 'custom_function', desc: 'SQL 查询执行（只读）', status: 'disabled', calls: 64, success: 97.1, latency: '1.4s' },
    { name: '工单创建', type: 'http_api', desc: '创建并指派客服工单', status: 'enabled', calls: 210, success: 95.7, latency: '320ms' },
  ],

  /* ---------- 对话日志 ---------- */
  conversations: [
    { id: 'conv-1024', agent: '智能客服助手', user: '张三', status: 'completed', turns: 4, tokens: 1280, cost: '¥0.12', sentiment: '正面', started: '今天 14:02' },
    { id: 'conv-1023', agent: '数据分析员', user: '李四', status: 'error', turns: 2, tokens: 640, cost: '¥0.05', sentiment: '—', started: '今天 13:41' },
    { id: 'conv-1022', agent: '智能客服助手', user: '王五', status: 'completed', turns: 6, tokens: 2140, cost: '¥0.19', sentiment: '中性', started: '今天 11:27' },
    { id: 'conv-1021', agent: '代码评审专家', user: '赵六', status: 'completed', turns: 3, tokens: 3860, cost: '¥0.42', sentiment: '正面', started: '昨天 17:50' },
    { id: 'conv-1020', agent: '运营文案生成器', user: '张三', status: 'completed', turns: 8, tokens: 5210, cost: '¥0.31', sentiment: '正面', started: '昨天 15:12' },
  ],
  conversationDetail: {
    meta: { id: 'conv-1024', agent: '智能客服助手', user: '张三', status: '已完成', turns: 4, tokens: 1280, cost: '¥0.12', started: '今天 14:02', sentiment: '正面' },
    turns: [
      { role: 'user', time: '14:02:11', text: '帮我查一下订单 SO-20261215-0092 的物流状态' },
      { role: 'assistant', time: '14:02:14', text: '您的订单已于 12 月 15 日从上海仓发出，当前位于杭州转运中心，预计明天 18:00 前送达。', trace: { steps: ['receive', 'tool_call: 订单查询', 'llm_call', 'response'], in: 820, out: 460, dur: '1,240ms', model: 'gpt-4o-mini' } },
      { role: 'user', time: '14:02:30', text: '什么时候能到？如果延迟了怎么办？' },
      { role: 'assistant', time: '14:02:33', text: '预计明天 18:00 前送达。若超过 48 小时未更新，可回复“申请工单”，我会为您创建加急工单。', trace: { steps: ['receive', 'retrieval: 客服知识库', 'llm_call', 'response'], in: 610, out: 380, dur: '980ms', model: 'gpt-4o-mini' } },
    ],
    annotation: { score: 4, tags: ['响应及时', '引用准确'], note: '用户问题已闭环，无转人工。', annotator: 'admin', time: '今天 15:00' },
  },

  /* ---------- 数据统计 ---------- */
  analytics: {
    overview: [
      { label: '近 7 日调用次数', value: '47,584', unit: '次', trend: 12.4, dir: 'up' },
      { label: '近 7 日 Token 消耗', value: '32.6', unit: 'M', trend: 8.2, dir: 'up' },
      { label: '近 7 日成本', value: '¥1,284', unit: '', trend: 3.1, dir: 'down' },
      { label: '平均成功率', value: '97.3', unit: '%', trend: 0.6, dir: 'up' },
    ],
    dailyTrend: [
      { d: '12-12', calls: 6200, tokens: 41 }, { d: '12-13', calls: 7100, tokens: 46 },
      { d: '12-14', calls: 6800, tokens: 44 }, { d: '12-15', calls: 8400, tokens: 55 },
      { d: '12-16', calls: 9200, tokens: 62 }, { d: '12-17', calls: 8600, tokens: 58 },
      { d: '12-18', calls: 1284, tokens: 20 },
    ],
    topAgents: [
      { name: '智能客服助手', calls: 3204, share: 0.72, success: 98.2 },
      { name: '数据分析员', calls: 2108, share: 0.47, success: 96.0 },
      { name: '运营文案生成器', calls: 1480, share: 0.33, success: 99.1 },
      { name: '代码评审专家', calls: 388, share: 0.09, success: 94.7 },
      { name: '合同审查助手', calls: 642, share: 0.14, success: 91.4 },
    ],
    modelDist: [
      { name: 'gpt-4o', value: 38, color: 'var(--primary)' },
      { name: 'gpt-4o-mini', value: 27, color: 'var(--teal)' },
      { name: 'deepseek-chat', value: 21, color: 'var(--accent)' },
      { name: '其他', value: 14, color: 'var(--slate)' },
    ],
    costDaily: [
      { d: '12-12', llm: 42, tool: 6, store: 3 }, { d: '12-13', llm: 48, tool: 7, store: 3 },
      { d: '12-14', llm: 45, tool: 5, store: 3 }, { d: '12-15', llm: 58, tool: 9, store: 4 },
      { d: '12-16', llm: 63, tool: 10, store: 4 }, { d: '12-17', llm: 59, tool: 9, store: 4 },
      { d: '12-18', llm: 12, tool: 2, store: 1 },
    ],
    evaluation: {
      avg: 4.4, pos: 72, neg: 8, mid: 20,
      byAgent: [
        { name: '智能客服助手', score: 4.6, samples: 3120 },
        { name: '运营文案生成器', score: 4.5, samples: 1480 },
        { name: '数据分析员', score: 4.1, samples: 890 },
        { name: '合同审查助手', score: 3.7, samples: 310 },
      ],
      hotQuestions: ['订单物流查询', '退款政策说明', '发票开具流程', '会员权益咨询', '改地址规则'],
    },
  },

  /* ---------- 工作台 ---------- */
  dashboard: {
    stats: [
      { label: '今日调用', value: '1,284', trend: '+12.5%', dir: 'up', note: '较昨日' },
      { label: 'Token 消耗（今日）', value: '2.4', unit: 'M', trend: '+8.2%', dir: 'up', note: '较昨日' },
      { label: '今日成本', value: '¥38.5', trend: '-3.1%', dir: 'down', note: '较昨日' },
      { label: '活跃 Agent', value: '3', unit: '/ 6', trend: '+1', dir: 'up', note: '较昨日' },
    ],
    trends: [
      { d: '12-12', calls: 1840, tokens: 96 }, { d: '12-13', calls: 2100, tokens: 104 },
      { d: '12-14', calls: 1760, tokens: 88 }, { d: '12-15', calls: 2420, tokens: 121 },
      { d: '12-16', calls: 2650, tokens: 132 }, { d: '12-17', calls: 2300, tokens: 118 },
      { d: '12-18', calls: 1284, tokens: 64 },
    ],
    topAgents: [
      { name: '智能客服助手', calls: 320, success: 98.2 },
      { name: '数据分析员', calls: 210, success: 96.0 },
      { name: '运营文案生成器', calls: 148, success: 99.1 },
      { name: '代码评审专家', calls: 88, success: 94.7 },
      { name: '合同审查助手', calls: 62, success: 91.4 },
    ],
    alerts: [
      { level: 'warning', message: 'DeepSeek 供应商连接异常，请检查 API Key', time: '07:55' },
      { level: 'info', message: '模型 claude-sonnet 已上线并完成压测', time: '昨天 16:20' },
      { level: 'critical', message: '合同审查助手 连续 3 次调用失败', time: '昨天 14:02' },
    ],
    resources: [
      { name: '模型配额（月）', used: 72, unit: '%' },
      { name: '向量索引空间', used: 48, unit: '%' },
      { name: 'MinIO 存储', used: 61, unit: '%' },
      { name: '对话日志保留', used: 83, unit: '%' },
    ],
  },

  /* ---------- 系统管理 ---------- */
  roles: [
    { code: 'super_admin', name: '超级管理员', isSystem: true, users: 1, desc: '全部权限码 + is_superuser 双重保险' },
    { code: 'admin', name: '管理员', isSystem: true, users: 4, desc: '全部权限码（含 system:* 与 assistant:use）' },
    { code: 'operator', name: '运营', isSystem: true, users: 7, desc: '业务模块 list/create/edit/test，不含 delete/publish/system' },
    { code: 'viewer', name: '只读用户', isSystem: true, users: 12, desc: '各模块 list + 对话日志 + 数据分析，不含 assistant:use' },
    { code: 'intern', name: '实习生', isSystem: false, users: 3, desc: '临时授权角色，按项目发放' },
  ],
  permissions: [
    { code: 'agent:list', module: 'agent', legacy: false }, { code: 'agent:create', module: 'agent', legacy: false },
    { code: 'agent:edit', module: 'agent', legacy: false }, { code: 'agent:delete', module: 'agent', legacy: false },
    { code: 'agent:test', module: 'agent', legacy: false }, { code: 'agent:publish', module: 'agent', legacy: false },
    { code: 'model:list', module: 'model', legacy: false }, { code: 'model:create', module: 'model', legacy: false },
    { code: 'model:edit', module: 'model', legacy: false }, { code: 'model:delete', module: 'model', legacy: false },
    { code: 'prompt:list', module: 'prompt', legacy: false }, { code: 'prompt:create', module: 'prompt', legacy: false },
    { code: 'prompt:edit', module: 'prompt', legacy: false }, { code: 'prompt:delete', module: 'prompt', legacy: false },
    { code: 'prompt:publish', module: 'prompt', legacy: false },
    { code: 'knowledge:list', module: 'knowledge', legacy: false }, { code: 'knowledge:create', module: 'knowledge', legacy: false },
    { code: 'knowledge:edit', module: 'knowledge', legacy: false }, { code: 'knowledge:delete', module: 'knowledge', legacy: false },
    { code: 'knowledge:test', module: 'knowledge', legacy: false },
    { code: 'tool:list', module: 'tool', legacy: false }, { code: 'tool:create', module: 'tool', legacy: false },
    { code: 'tool:edit', module: 'tool', legacy: false }, { code: 'tool:delete', module: 'tool', legacy: false },
    { code: 'tool:test', module: 'tool', legacy: false },
    { code: 'conversation:list', module: 'conversation', legacy: false }, { code: 'conversation:export', module: 'conversation', legacy: false },
    { code: 'analytics:view', module: 'analytics', legacy: false }, { code: 'system:user:manage', module: 'system', legacy: false },
    { code: 'system:role:manage', module: 'system', legacy: false }, { code: 'system:permission:manage', module: 'system', legacy: false },
    { code: 'system:audit:view', module: 'system', legacy: false }, { code: 'assistant:use', module: 'assistant', legacy: false },
    { code: 'agent:*', module: '—', legacy: true }, { code: 'user:list', module: '—', legacy: true },
  ],
  auditLogs: [
    { id: 9012, username: 'admin', action: 'login_success', module: 'auth', target: '—', ip: '10.20.1.5', time: '今天 09:12' },
    { id: 9011, username: 'ops_li', action: 'delete', module: 'agent', target: 'agents/7 旧版助手', ip: '10.20.1.8', time: '今天 09:03' },
    { id: 9010, username: 'dev_zhao', action: 'update', module: 'user', target: 'users/42', ip: '10.20.2.19', time: '昨天 19:44' },
    { id: 9009, username: 'audit_chen', action: 'login_fail', module: 'auth', target: '—', ip: '10.31.6.20', time: '昨天 18:02' },
    { id: 9008, username: 'admin', action: 'update', module: 'role', target: 'roles/operator 权限调整', ip: '10.20.1.5', time: '昨天 16:30' },
    { id: 9007, username: 'ops_li', action: 'delete', module: 'knowledge', target: 'kbs/9', ip: '10.20.1.8', time: '前天 11:21' },
  ],
  apiKeys: [
    { name: '生产环境-客服网关', key: 'sk-cg-••••••4f2a', owner: 'admin', scope: 'agent:invoke', lastUsed: '2 分钟前', expires: '2027-06-30' },
    { name: 'BI 报表只读', key: 'sk-cg-••••••9c11', owner: 'ops_li', scope: 'analytics:read', lastUsed: '昨天', expires: '2027-01-31' },
  ],
  alertRules: [
    { name: '调用成本日超阈值', condition: '日成本 > ¥200', level: 'warning', channels: '企业微信 / 邮件', enabled: true },
    { name: 'Agent 连续失败', condition: '连续失败 ≥ 3 次', level: 'critical', channels: '企业微信 / 短信', enabled: true },
    { name: '供应商连接异常', condition: '连接测试失败 ≥ 2 次', level: 'warning', channels: '邮件', enabled: false },
  ],
  settings: [
    { key: '平台名称', value: '辰光 Agent 平台' },
    { key: '默认 Agent 超时', value: '60s' },
    { key: '对话日志保留期', value: '90 天' },
    { key: '审计日志保留', value: '永久（待运维确认）' },
    { key: 'JWT 有效期', value: '30 分钟' },
    { key: '知识库对象存储', value: 'MinIO / bucket: chenguang-kb' },
  ],
};
