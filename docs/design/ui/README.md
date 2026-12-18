# 辰光 Agent 平台 · UI 原型（静态 HTML）

> 本目录为**辰光 Agent 平台**的静态 UI 原型，纯 HTML + CSS + JavaScript，浏览器直接打开即可交互查看；每个页面配套一张高清 PNG 截图（`png/`）。设计基线：`docs/prd/PROJECT_SPEC_V3.md` + `docs/design/plans/*`。
>
> 主题：**商用 · 科技 · 淡蓝色系**（不使用红/粉等另类色；「异常/失败」以琥珀、中性灰蓝表达，避免红色语义）。

## 打开方式

- 直接双击任一 `*.html`（依赖 `css/` 与 `js/` 同目录结构，浏览器本地打开即可，无外部 CDN、无构建）。
- 登录页演示账号：`admin` / `123456`（验证码任意点击刷新，输入图上 4 位字符即可；错误验证码/密码会触发对应错误提示）。
- 从 `login.html` 或 `index.html` 进入，侧边栏可在各模块间跳转。

## 页面清单（17 页）

| 文件 | 页面 | 对应路由 / 计划书 |
|---|---|---|
| `login.html` | 登录（验证码 + 品牌日出母题） | `/login` · auth-plan |
| `index.html` | 工作台（指标卡/趋势/排行/告警/资源） | `/` · dashboard-plan |
| `agents.html` | Agent 列表（卡片/表格切换 + 筛选） | `/agents` · agent-plan |
| `agent-create.html` | 创建 / 编辑 Agent 表单 | `/agents/create` · agent-plan |
| `agent-detail.html` | Agent 详情（配置/指标/版本线） | `/agents/:id` · agent-plan |
| `agent-test.html` | 测试对话（Mock 流式 + Trace） | `/agents/:id/test` · agent-plan |
| `agent-versions.html` | 版本管理（发布 + 回滚） | `/agents/:id/versions` · agent-plan |
| `agent-monitor.html` | 运行监控（调用/成功率/延迟） | `/agents/:id/monitor` · agent-plan |
| `models.html` | 模型 + 供应商管理（双标签） | `/models*` · model-plan |
| `prompts.html` | Prompt 管理（版本 + 表单） | `/prompts*` · prompt-plan |
| `knowledge.html` | 知识库（列表/文档/分段/检索测试） | `/knowledge*` · knowledge-plan |
| `tools.html` | 工具管理（启停/测试/Function 定义） | `/tools*` · tool-plan |
| `conversations.html` | 对话日志列表（筛选 + 导出） | `/conversations` · conversation-plan |
| `conversation-detail.html` | 会话详情（对话流 + Trace + 标注） | `/conversations/:id` · conversation-plan |
| `analytics.html` | 数据统计（用量/成本/效果评估） | `/analytics*` · analytics-plan |
| `system.html` | 系统管理（用户/角色/权限/审计/密钥/告警/配置） | `/system/*` · system-plan |
| `forbidden.html` | 403 无权限页（40301/40302） | 全局 · rbac-plan |

## 目录结构

```
docs/design/ui/
├── css/
│   ├── tokens.css      # 设计令牌（色板/圆角/阴影/字体）
│   ├── layout.css      # 侧边栏/顶栏/卡片/表格/表单/按钮
│   ├── components.css  # 登录页/助手气泡/聊天气泡/403/标签页
│   └── charts.css      # 纯 SVG/CSS 图表（折线/柱状/环形/排行）
├── js/
│   ├── data.js         # 全部模拟数据（Mock）
│   ├── common.js       # 布局渲染/图标/图表/弹层/事件委托
│   └── pages/          # 每页一个脚本（页面结构与交互）
├── *.html              # 17 个页面（样式与脚本全部外链，页面本身无内联样式/脚本）
├── png/                # 17 张高清 PNG（3200×2000，2x 缩放）
└── README.md
```

## 设计决策要点

- **淡蓝商用科技**：主操作色钢蓝 `#3589C8`，侧边栏深海蓝 `#0E2540`，页面底色 `#F0F4F9`；成功青绿 `#2E9C8E`、警示琥珀 `#B97A24`、中性灰蓝 `#5C6E88`。
- **唯一重笔**：登录页「辰光」日出母题（同心淡蓝日光盘 + 网格底纹），其余页面克制，信息密度优先。
- **无模板化痕迹**：无全大写标签、无点分 meta 串、无 "→" 按钮；数字统一 `tabular-nums`，权限码/模型 ID/会话 ID 用等宽字体。
- **权限显隐语义**：删除/回滚等写操作按钮带 `data-action="confirm"` 二次确认；内置角色删除按钮置灰（35002）；遗留权限码标注「遗留码」；系统管理页审计标签标注「已切换真实接口 /audit-logs」。

## 说明

- 纯静态原型，交互为前端 Mock（按钮点击弹确认框/Toast，不真正落库）。
- 图表为内联 SVG/CSS 绘制，无第三方图表库依赖。
- 本目录与既有 `docs/ui/v1~v9`（早期原型）相互独立；`ChenguangAgentDesign.md` 为历史设计规范，本套原型按 V3 与「淡蓝商用科技」主题重构配色与组件。

## 审查记录（rongchuang-review-commit-push）

### 第 1 轮 AI 审核（2026-12-18，AI-Review-Agent）

- **结论**：需修订后通过（H 2 / M 6 / L 10），以下均已核验并修订：
  - **H1 静态 HTML 内联样式**：`login.html` 3 处内联 `style` → 迁入 `components.css`（`.login-submit-row` / `.btn--block`）；全量 17 个 HTML 复检无内联 `style`、无内联事件、无 `<style>`、无非外链 `<script>`。另将通用 `td nowrap` 内联样式抽为 `.nowrap` 类，Toast/确认弹窗由 `cssText` 改为 CSS 类（`.ui-toast` / `.confirm-overlay` / `.confirm-card`），`conversations.js` 行内 `onclick` 改为 `data-href` + 事件委托。JS 模板中的其余 `style="…"` 为运行时动态值（柱高/进度宽/显隐），保留在 JS 内，不属于 HTML 内联样式。
  - **H2 权限码 seed 不完整**：`data.js permissions` 补齐 13 个 V3 生效权限码（prompt ×5、tool ×5、knowledge edit/delete/test ×3），现共 33 个 V3 码 + 2 个遗留码。
  - **M3 孤儿页**：`agent-detail.js` 操作区新增「运行监控」入口指向 `agent-monitor.html`。
  - **M4 错链**：`prompts.js` 创建按钮改为页内 `#promptForm` 锚点；`knowledge.js` / `tools.js` 创建按钮改为 `data-action="confirm"` 演示弹层（不再指向 `agent-create.html`）。
  - **M5 模型行操作**：`models.js` 测试/编辑改为确认弹层（注明 `/models/:id/test` 为前端占位路由，唯一真实 test 端点为 `/providers/:id/test`）。
  - **M6 供应商数据**：`DeepSeek` 类型改 `custom`；新增 `Anthropic`（type=`anthropic`）供应商，`claude-sonnet` 归属 `Anthropic`。
  - **M7 币种**：models 增加 `currency: 'USD'`，表格按币种符号渲染，与表单「USD/1K」一致。
  - **M8 审计筛选**：`system.js` 审计日志模块下拉补齐 10 个固定 `module` 词汇，操作下拉补齐 5 个固定 `action`。
  - **L 项**：行内启停按钮改为 `confirm`；agent 卡片/表头「今日调用」改「近 7 日调用」；`agent-test` 模型统一为 `gpt-4o`；`analytics` 概览数值与 7 日趋势对齐（47,584 / 32.6M）；`prompts` 改引 `prompt-plan`；审计 badge 写全 `GET /api/v1/audit-logs`；内置角色删除按钮改用 `.btn[disabled]` 并外包 `title`；`forbidden.js` 取消侧栏高亮，`system.html` 增加「预览 403 无权限页」入口；助手面板补 `assistant:use` 说明，通知铃铛改指 `system.html`；删除未使用的 `notFound`；新增 `.code-block` 类替换工具详情 `<pre>` 内联样式；`.ic` 全局尺寸补全（修复 tabs / badge 内图标过大）；修复 `.bar` 内联元素不显示高度导致柱状图不可见的问题。
- **审查后复验**：17 个页面 Chrome 无头 DOM 渲染通过、无 JS 报错；17 张 PNG 已按修订后代码重新生成（3200×2000）。

### 第 1 轮人工审查（2026-12-18，用户审核单）

- **状态**：用户已审核并确认通过（2026-12-18，回复「通过」）。
