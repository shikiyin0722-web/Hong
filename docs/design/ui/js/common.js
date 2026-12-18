/* ============================================================
   辰光 Agent 平台 · UI 原型 — 公共脚本
   布局（侧边栏/顶栏）· 图表 · 弹层 · 工具函数（无外部依赖）
   依赖：data.js（MOCK）
   ============================================================ */

/* ---------------- 图标（stroke 线性图标，24 视口） ---------------- */
const ICONS = {
  dashboard: '<rect x="3" y="3" width="7" height="9" rx="1"/><rect x="14" y="3" width="7" height="5" rx="1"/><rect x="14" y="12" width="7" height="9" rx="1"/><rect x="3" y="16" width="7" height="5" rx="1"/>',
  bot: '<path d="M12 8V4"/><circle cx="12" cy="3" r="1"/><rect x="5" y="8" width="14" height="11" rx="2.5"/><path d="M9.5 13h.01M14.5 13h.01" style="stroke-width:2.6"/>',
  cpu: '<rect x="6" y="6" width="12" height="12" rx="2"/><path d="M9 2v3M15 2v3M9 19v3M15 19v3M2 9h3M2 15h3M19 9h3M19 15h3"/><rect x="10" y="10" width="4" height="4" rx="0.5"/>',
  'file-text': '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/><path d="M9 13h6M9 17h6"/>',
  book: '<path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/>',
  wrench: '<path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.7-3.7a6 6 0 0 1-7.9 7.9l-6.9 6.9a2.1 2.1 0 0 1-3-3l6.9-6.9a6 6 0 0 1 7.9-7.9z"/>',
  message: '<path d="M21 11.5a8.5 8.5 0 0 1-8.5 8.5c-1.5 0-3-.4-4.2-1.1L3 20l1.1-5.3A8.5 8.5 0 1 1 21 11.5z"/>',
  chart: '<path d="M5 20v-6M12 20V8M19 20v-10"/><path d="M3 20h18"/>',
  shield: '<path d="M12 2 4 5v6c0 5 3.4 8.6 8 11 4.6-2.4 8-6 8-11V5z"/>',
  users: '<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.9M16 3.1a4 4 0 0 1 0 7.8"/>',
  user: '<path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/>',
  'log-out': '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9"/>',
  search: '<circle cx="11" cy="11" r="7"/><path d="m21 21-4.3-4.3"/>',
  bell: '<path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9M10.3 21a2 2 0 0 0 3.4 0"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  'chevron-down': '<path d="m6 9 6 6 6-6"/>',
  'chevron-right': '<path d="m9 6 6 6-6 6"/>',
  'chevron-left': '<path d="m15 6-6 6 6 6"/>',
  trash: '<path d="M3 6h18M8 6V4a1 1 0 0 1 1-1h6a1 1 0 0 1 1 1v2M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/>',
  pen: '<path d="M17 3a2.8 2.8 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5z"/>',
  play: '<path d="m6 4 14 8-14 8z"/>',
  pause: '<path d="M8 5v14M16 5v14"/>',
  check: '<path d="m4 12 5 5L20 6"/>',
  'check-circle': '<circle cx="12" cy="12" r="10"/><path d="m8 12 3 3 5-6"/>',
  x: '<path d="M6 6l12 12M18 6 6 18"/>',
  refresh: '<path d="M21 12a9 9 0 1 1-2.6-6.4M21 3v5h-5"/>',
  send: '<path d="m22 2-7 20-4-9-9-4z"/><path d="M22 2 11 13"/>',
  info: '<circle cx="12" cy="12" r="10"/><path d="M12 8h.01M12 12v4"/>',
  warning: '<path d="M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0zM12 9v4M12 17h.01"/>',
  clock: '<circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/>',
  tag: '<path d="M12.6 2.6A2 2 0 0 0 11.2 2H4a2 2 0 0 0-2 2v7.2c0 .5.2 1 .6 1.4l8.5 8.5a2 2 0 0 0 2.8 0l7.2-7.2a2 2 0 0 0 0-2.8z"/><path d="M7.5 7.5h.01"/>',
  download: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M7 10l5 5 5-5M12 15V3"/>',
  upload: '<path d="M12 16V4M7 9l5-5 5 5M5 20h14"/>',
  database: '<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 1.7 3.6 3 8 3s8-1.3 8-3V5M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/>',
  zap: '<path d="M13 2 4 14h6l-1 8 9-12h-6z"/>',
  sliders: '<path d="M4 21v-7M4 10V3M12 21v-9M12 8V3M20 21v-5M20 12V3M2 14h4M10 8h4M18 16h4"/>',
  layers: '<path d="m12 2 9 5-9 5-9-5zM3 12l9 5 9-5M3 17l9 5 9-5"/>',
  code: '<path d="m8 6-6 6 6 6M16 6l6 6-6 6"/>',
  'arrow-up': '<path d="M7 17 17 7M8 7h9v9"/>',
  'arrow-down': '<path d="m7 7 10 10M17 8v9H8"/>',
  star: '<path d="m12 3 2.7 5.8 6.3.7-4.7 4.2 1.3 6.1L12 16.8 6.4 20l1.3-6.1L3 9.7l6.3-.7z"/>',
  key: '<circle cx="8" cy="15" r="5"/><path d="M11.5 11.5 21 2M16 7l3 3"/>',
  folder: '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
  file: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/>',
  'more-h': '<circle cx="5" cy="12" r="1.2"/><circle cx="12" cy="12" r="1.2"/><circle cx="19" cy="12" r="1.2"/>',
  external: '<path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6M15 3h6v6M10 14 21 3"/>',
  activity: '<path d="M22 12h-4l-3 9L9 3l-3 9H2"/>',
  branch: '<path d="M6 3v12"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="6" r="3"/><path d="M18 9a9 9 0 0 1-9 9"/>',
  power: '<path d="M12 2v8M6.4 6.4a8 8 0 1 0 11.2 0"/>',
  sparkles: '<path d="M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9z"/><path d="M19 15l.8 2.2L22 18l-2.2.8L19 21l-.8-2.2L16 18l2.2-.8z"/>',
  copy: '<rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>',
  hash: '<path d="M4 9h16M4 15h16M10 3 8 21M16 3l-2 18"/>',
  shieldCheck: '<path d="M12 2 4 5v6c0 5 3.4 8.6 8 11 4.6-2.4 8-6 8-11V5z"/><path d="m9 12 2 2 4-5"/>',
};

function icon(name, cls) {
  return `<svg class="ic ${cls || ''}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICONS[name] || ''}</svg>`;
}

/* ---------------- 导航结构 ---------------- */
const NAV = [
  { label: '概览', items: [{ href: 'index.html', icon: 'dashboard', label: '工作台' }] },
  {
    label: 'Agent 资源',
    items: [
      { href: 'agents.html', icon: 'bot', label: 'Agent 管理' },
      { href: 'models.html', icon: 'cpu', label: '模型管理' },
      { href: 'prompts.html', icon: 'file-text', label: 'Prompt 管理' },
      { href: 'knowledge.html', icon: 'book', label: '知识库管理' },
      { href: 'tools.html', icon: 'wrench', label: '工具管理' },
    ],
  },
  {
    label: '分析与审计',
    items: [
      { href: 'conversations.html', icon: 'message', label: '对话日志' },
      { href: 'analytics.html', icon: 'chart', label: '数据统计' },
    ],
  },
  { label: '系统', items: [{ href: 'system.html', icon: 'shield', label: '系统管理' }] },
];

/* ---------------- 布局渲染 ---------------- */
function sidebarHtml(activeHref) {
  const u = MOCK.currentUser;
  const groups = NAV.map((g) => {
    const items = g.items
      .map((i) => {
        const cls = i.href === activeHref ? 'nav-item active' : 'nav-item';
        return `<a class="${cls}" href="${i.href}">${icon(i.icon)}<span>${i.label}</span></a>`;
      })
      .join('');
    return `<div class="nav-group-title">${g.label}</div>${items}`;
  }).join('');
  return `
  <aside class="sidebar">
    <a class="sidebar__brand" href="index.html">
      <div class="sidebar__logo">辰</div>
      <div><div class="sidebar__brand-name">辰光 Agent 平台</div><div class="sidebar__brand-sub">CHENGUANG</div></div>
    </a>
    <nav class="sidebar__nav">${groups}</nav>
    <div class="sidebar__user">
      <div class="sidebar__avatar">${u.initial}</div>
      <div><div class="sidebar__user-name">${u.displayName}</div><div class="sidebar__user-role">${u.roleLabel} · ${u.name}</div></div>
      <a class="sidebar__logout" href="login.html" title="退出登录">${icon('log-out')}</a>
    </div>
  </aside>`;
}

function topbarHtml({ crumb, title }) {
  const u = MOCK.currentUser;
  const path = crumb.map((c, i) => (i === crumb.length - 1 ? `<b>${c}</b>` : c)).join('  >  ');
  return `
  <header class="topbar">
    <div>
      <div class="topbar__crumb">${path}</div>
      <div class="topbar__title">${title}</div>
    </div>
    <div class="topbar__search">${icon('search')}<span>搜索 Agent / 模型 / 知识库 / 会话…</span></div>
    <a class="topbar__icon" href="system.html" title="通知">${icon('bell')}<i class="dot"></i></a>
  </header>`;
}

function assistantHtml() {
  return `
  <button class="assistant-fab" id="assistantFab" title="智能助手" aria-label="打开智能助手">${icon('sparkles')}</button>
  <div class="assistant-panel" id="assistantPanel">
    <div class="assistant-panel__head">
      <b>智能助手</b>
      <span>即将上线 · 二期能力</span>
    </div>
    <div class="assistant-panel__body">
      <div class="notice">${icon('info')}<div>智能助手将在下一版本上线。上线后您可以直接对平台内的 Agent 与知识库提问，获得路由式问答与流式回答，会话将自动计入对话日志与用量统计。入口受 <code class="mono">assistant:use</code> 权限码控制（viewer 默认不显示）。</div></div>
      <div class="assistant-panel__input">
        <input placeholder="对话能力建设中…" disabled>
        <button disabled aria-label="发送">${icon('send')}</button>
      </div>
    </div>
  </div>`;
}

/**
 * 挂载完整布局。
 * @param {object} o
 * @param {string[]} o.crumb   面包屑
 * @param {string}   o.title   页头标题
 * @param {string}   o.active  当前激活的侧边栏链接（如 'agents.html'）
 * @param {string}   o.content 内容区 HTML
 * @param {boolean}  [o.assistant=true] 是否显示助手气泡
 */
function mountLayout(o) {
  document.body.insertAdjacentHTML('afterbegin', sidebarHtml(o.active));
  document.body.insertAdjacentHTML(
    'afterbegin',
    `<main class="main">${topbarHtml({ crumb: o.crumb, title: o.title })}<div class="content" id="pageContent">${o.content}</div></main>`
  );
  if (o.assistant !== false) document.body.insertAdjacentHTML('beforeend', assistantHtml());
  const fab = document.getElementById('assistantFab');
  if (fab) {
    fab.addEventListener('click', () => {
      const p = document.getElementById('assistantPanel');
      p.classList.toggle('open');
      fab.setAttribute('aria-expanded', p.classList.contains('open'));
    });
  }
}

/* ---------------- 页面头 ---------------- */
function pageHead(title, desc, actionsHtml = '') {
  return `
  <div class="page-head">
    <div><h1>${title}</h1>${desc ? `<p>${desc}</p>` : ''}</div>
    <div class="page-head__actions">${actionsHtml}</div>
  </div>`;
}

/* ---------------- 状态徽标 ---------------- */
const BADGES = {
  agent: { active: ['primary', '运行中'], inactive: ['slate', '已停止'], error: ['amber', '异常'], draft: ['plain', '草稿'] },
  model: { available: ['teal', '可用'], disabled: ['slate', '已停用'] },
  provider: { connected: ['teal', '已连接'], disconnected: ['slate', '未连接'], error: ['amber', '连接异常'] },
  kb: { ready: ['teal', '就绪'], indexing: ['primary', '索引中'], error: ['amber', '索引异常'], empty: ['slate', '空库'] },
  kbdoc: { completed: ['teal', '已完成'], processing: ['primary', '处理中'], pending: ['slate', '待处理'], failed: ['amber', '失败'] },
  tool: { enabled: ['teal', '已启用'], disabled: ['slate', '已禁用'], error: ['amber', '异常'] },
  conv: { completed: ['teal', '已完成'], active: ['primary', '进行中'], error: ['amber', '异常'], abandoned: ['slate', '已放弃'] },
  prompt: { published: ['teal', '已发布'], draft: ['slate', '草稿'] },
  sentiment: { 正面: ['teal', '正面'], 中性: ['slate', '中性'], 负面: ['amber', '负面'], '—': ['plain', '—'] },
  user: { true: ['teal', '启用'], false: ['slate', '停用'] },
};

function badge(kind, key, textOverride) {
  const map = BADGES[kind] || {};
  const pair = map[key] || ['plain', key];
  const cls = pair[0];
  const txt = textOverride || pair[1];
  return `<span class="badge badge--${cls}">${txt}</span>`;
}

/* ---------------- 表格 ---------------- */
function tableHtml(cols, rows, minWidth) {
  const t = document.createElement('table');
  t.className = 'data';
  if (minWidth) t.style.minWidth = minWidth;
  return `
  <div class="table-wrap">
    <table class="data">
      <thead><tr>${cols.map((c) => `<th style="${c.width ? `width:${c.width}` : ''}">${c.label}</th>`).join('')}</tr></thead>
      <tbody>
        ${rows
          .map(
            (r) =>
              `<tr>${cols
                .map((c) => `<td>${c.render ? c.render(r) : r[c.k] != null ? r[c.k] : '—'}</td>`)
                .join('')}</tr>`)
          .join('')}
      </tbody>
    </table>
  </div>`;
}

function pagerHtml(total, page, pageSize) {
  const pages = Math.max(1, Math.ceil(total / pageSize));
  let btns = '';
  for (let i = 1; i <= pages && i <= 7; i++) btns += `<button class="page ${i === page ? 'current' : ''}">${i}</button>`;
  return `<div class="pager"><span>共 ${total} 条</span><span style="flex:1"></span>${btns}<span>每页 ${pageSize} 条</span></div>`;
}

/* ---------------- 图表 ---------------- */
let _gid = 0;

/** 双序列折线图（面积填充） */
function lineChart(series, opts = {}) {
  const w = opts.w || 560, h = opts.h || 210;
  const p = { l: 40, r: 12, t: 14, b: 26 };
  const all = series.flatMap((s) => s.points.map((pt) => pt.v));
  const max = Math.max(1, ...all) * 1.15;
  const n = series[0].points.length;
  const gid = 'gradPrimary' + _gid++;
  const X = (i) => p.l + ((w - p.l - p.r) * i) / (n - 1);
  const Y = (v) => h - p.b - ((h - p.t - p.b) * v) / max;
  const grid = [0, 0.25, 0.5, 0.75, 1]
    .map((f) => {
      const yy = p.t + (h - p.t - p.b) * f;
      return `<line class="gridline" x1="${p.l}" y1="${yy}" x2="${w - p.r}" y2="${yy}"/><text class="axis-label" x="2" y="${yy + 3}">${Math.round(max * (1 - f))}</text>`;
    })
    .join('');
  const xlabels = series[0].points
    .map((pt, i) => `<text class="axis-label" x="${X(i)}" y="${h - 7}" text-anchor="middle">${pt.x}</text>`)
    .join('');
  const paths = series
    .map((s, si) => {
      const d = s.points.map((pt, i) => `${i ? 'L' : 'M'}${X(i)},${Y(pt.v).toFixed(1)}`).join(' ');
      const area =
        si === 0
          ? `<path class="area-main" style="fill:url(#${gid})" d="${d} L${X(n - 1)},${h - p.b} L${X(0)},${h - p.b} Z"/>`
          : '';
      return area + `<path class="${si === 0 ? 'line-main' : 'line-sub'}" d="${d}"/>`;
    })
    .join('');
  const legend =
    series.length > 1
      ? `<div class="legend" style="margin-top:10px">${series
          .map((s, si) => `<span><i style="background:${si === 0 ? 'var(--primary)' : 'var(--teal)'}"></i>${s.name}</span>`)
          .join('')}</div>`
      : '';
  return `<svg viewBox="0 0 ${w} ${h}" class="chart-line"><defs><linearGradient id="${gid}" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="rgba(53,137,200,.28)"/><stop offset="100%" stop-color="rgba(53,137,200,0)"/></linearGradient></defs>${grid}${paths}${xlabels}</svg>${legend}`;
}

/** 单色柱状图 */
function barChart(items, opts = {}) {
  const max = Math.max(1, ...items.map((i) => i.value)) * 1.05;
  const barH = opts.areaH || 130;
  const bars = items
    .map(
      (it) =>
        `<div class="bar-col"><div class="bar-value">${it.valueLabel != null ? it.valueLabel : it.value}</div>
        <div class="bar-stack" style="align-items:center"><i class="bar ${it.cls || ''}" style="height:${Math.max(3, Math.round((it.value / max) * barH))}px"></i></div>
        <div class="bar-label">${it.label}</div></div>`
    )
    .join('');
  const legend =
    opts.legend && opts.legend.length
      ? `<div class="legend" style="margin-top:12px">${opts.legend
          .map((l) => `<span><i style="background:${l.color}"></i>${l.name}</span>`)
          .join('')}</div>`
      : '';
  return `<div class="chart-bars">${bars}</div>${legend}`;
}

/** 环形占比图 */
function donut(items, opts = {}) {
  const size = opts.size || 148;
  const r = size / 2 - 10;
  const c = 2 * Math.PI * r;
  const total = items.reduce((s, i) => s + i.value, 0) || 1;
  let acc = 0;
  const segs = items
    .map((it) => {
      const frac = it.value / total;
      const el = `<circle r="${r}" cx="${size / 2}" cy="${size / 2}" stroke="${it.color}" stroke-dasharray="${(frac * c).toFixed(1)} ${(c - frac * c).toFixed(1)}" stroke-dashoffset="${(-acc * c).toFixed(1)}" transform="rotate(-90 ${size / 2} ${size / 2})"/>`;
      acc += frac;
      return el;
    })
    .join('');
  const center = opts.center != null ? `<text x="${size / 2}" y="${size / 2 + 4}" text-anchor="middle" style="font-size:15px;font-weight:700;fill:var(--ink)">${opts.center}</text>` : '';
  return `
  <div class="donut-row">
    <svg class="donut" width="${size}" height="${size}" viewBox="0 0 ${size} ${size}">
      <circle r="${r}" cx="${size / 2}" cy="${size / 2}" stroke="var(--line-soft)"/>
      ${segs}${center}
    </svg>
    <div class="donut-legend">
      ${items.map((it) => `<div class="lg"><i style="background:${it.color}"></i>${it.name}<b>${it.valueLabel != null ? it.valueLabel : it.value + '%'}</b></div>`).join('')}
    </div>
  </div>`;
}

/** 横向排行条 */
function rankList(items) {
  const max = Math.max(...items.map((i) => i.calls)) || 1;
  return `<div class="rank-list">${items
    .map(
      (it, i) => `<div class="rank-item">
      <div class="rank-top"><span class="rank-num">${i + 1}</span><b>${it.name}</b>
      <span class="rank-val">${it.calls} 次${it.success != null ? ` · 成功率 ${it.success}%` : ''}</span></div>
      <div class="meter ${it.success != null && it.success < 93 ? 'meter--amber' : ''}"><i style="width:${Math.round((it.calls / max) * 100)}%"></i></div>
    </div>`
    )
    .join('')}</div>`;
}

/** 资源使用率行 */
function meterRows(items) {
  return `<div style="display:flex;flex-direction:column;gap:16px">${items
    .map((it) => {
      const cls = it.used >= 90 ? 'meter--amber' : it.used >= 80 ? 'meter--amber' : '';
      return `<div>
        <div class="row spread small" style="margin-bottom:6px"><span>${it.name}</span><b>${it.used}${it.unit}</b></div>
        <div class="meter ${cls}"><i style="width:${it.used}%"></i></div>
      </div>`;
    })
    .join('')}</div>`;
}

/* ---------------- 弹层：Toast / 确认框 ---------------- */
function toast(msg) {
  let el = document.getElementById('uiToast');
  if (!el) {
    el = document.createElement('div');
    el.id = 'uiToast';
    el.className = 'ui-toast';
    document.body.appendChild(el);
  }
  el.textContent = msg;
  el.classList.add('show');
  clearTimeout(el._t);
  el._t = setTimeout(() => el.classList.remove('show'), 2200);
}

/** 二次确认弹窗（删除/回滚等） */
function confirmDialog({ title, message, okText = '确认', danger = false }, onOk) {
  const overlay = document.createElement('div');
  overlay.className = 'confirm-overlay';
  overlay.innerHTML = `
    <div class="confirm-card">
      <div class="confirm-card__title">${title}</div>
      <div class="confirm-card__msg">${message}</div>
      <div class="confirm-card__actions">
        <button class="btn btn--ghost" data-close>取消</button>
        <button class="btn ${danger ? 'btn--danger' : 'btn--primary'}" data-ok>${okText}</button>
      </div>
    </div>`;
  const close = () => overlay.remove();
  overlay.addEventListener('click', (e) => e.target === overlay && close());
  overlay.querySelector('[data-close]').addEventListener('click', close);
  overlay.querySelector('[data-ok]').addEventListener('click', () => {
    close();
    onOk && onOk();
  });
  document.body.appendChild(overlay);
}

/* ---------------- 通用事件委托（演示交互） ---------------- */
document.addEventListener('click', (e) => {
  /* 行跳转：tr[data-href]（排除行内链接与按钮） */
  const row = e.target.closest('[data-href]');
  if (row && !e.target.closest('a, button, input, select, textarea, label')) {
    location.href = row.dataset.href;
    return;
  }
  const btn = e.target.closest('[data-action]');
  if (!btn) return;
  const act = btn.dataset.action;
  if (act === 'confirm') {
    const msg = btn.dataset.msg || '确认执行该操作？';
    confirmDialog({ title: '请确认', message: msg, okText: btn.dataset.okText || '确认', danger: btn.dataset.danger === '1' }, () => {
      toast(btn.dataset.doneMsg || '操作已执行（演示）');
    });
    return;
  }
  if (act === 'toggle-switch') {
    const sw = btn;
    sw.setAttribute('aria-checked', sw.getAttribute('aria-checked') === 'true' ? 'false' : 'true');
    toast('状态已切换（演示）');
    return;
  }
  if (act === 'tab') {
    const group = btn.closest('.tabs');
    group.querySelectorAll('.tab').forEach((t) => t.classList.toggle('active', t === btn));
    const panels = document.querySelectorAll('[data-tab-panel]');
    panels.forEach((p) => (p.style.display = p.dataset.tabPanel === btn.dataset.tab ? '' : 'none'));
    return;
  }
});
