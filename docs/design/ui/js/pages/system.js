/* 系统管理 — 用户 / 角色 / 权限 / 审计 / API 密钥 / 告警规则 / 系统配置 */
(function () {
  const m = MOCK;

  const userRows = m.users.map((u) => `
  <tr>
    <td class="cell-main"><b>${u.username}</b> ${u.superuser ? '<span class="badge badge--primary" style="margin-left:6px">超级管理员</span>' : ''}</td>
    <td class="mono">${u.email}</td>
    <td>${u.roles.map((r) => `<span class="badge badge--plain" style="margin:0 4px 0 0">${r}</span>`).join('')}</td>
    <td>${badge('user', u.active)}</td>
    <td>${u.lastLogin}</td>
    <td>${u.createdAt}</td>
    <td class="nowrap">
      <button class="btn btn--soft btn--sm" data-action="confirm" data-msg="为用户 ${u.username} 分配角色（system:user:manage）" data-done-msg="角色已分配（演示）">分配角色</button>
      ${u.username !== 'admin' ? `<button class="btn btn--ghost btn--sm" data-action="confirm" data-danger="1" data-msg="删除用户 ${u.username}？其名下资源将变为公共资源（created_by 置 NULL）" data-done-msg="用户已删除（演示）">${icon('trash')}</button>` : ''}
    </td>
  </tr>`).join('');

  const roleRows = m.roles.map((r) => `
  <tr>
    <td class="cell-main mono">${r.code} ${r.isSystem ? '<span class="badge badge--amber" style="margin-left:6px">内置</span>' : ''}</td>
    <td>${r.name}</td>
    <td class="small">${r.desc}</td>
    <td class="mono">${r.users}</td>
    <td class="nowrap">
      <button class="btn btn--soft btn--sm" data-action="confirm" data-msg="调整角色 ${r.code} 的权限矩阵（system:role:manage，实时生效）" data-done-msg="权限已更新（演示）">${icon('shieldCheck')} 分配权限</button>
      ${r.isSystem
        ? `<span title="内置角色不可删除（35002）"><button class="btn btn--ghost btn--sm" disabled aria-label="内置角色不可删除">${icon('trash')}</button></span>`
        : `<button class="btn btn--ghost btn--sm" data-action="confirm" data-danger="1" data-msg="删除角色 ${r.code}？该角色 ${r.users} 名用户将失去对应权限" data-done-msg="角色已删除（演示）">${icon('trash')}</button>`}
    </td>
  </tr>`).join('');

  const permRows = m.permissions.map((p) => `
  <tr>
    <td class="mono cell-main">${p.code}</td>
    <td>${p.module !== '—' ? `<span class="badge badge--plain">${p.module}</span>` : '<span class="muted">—</span>'}</td>
    <td>${p.legacy ? '<span class="badge badge--amber">遗留码</span>' : '<span class="badge badge--teal">V3 生效</span>'}</td>
    <td class="small">${p.legacy ? '保留展示，不再参与拦截（幂等共存）' : '精确字符串匹配，不支持通配'}</td>
  </tr>`).join('');

  const auditRows = m.auditLogs.map((l) => `
  <tr>
    <td class="mono">${l.id}</td>
    <td class="cell-main">${l.username}</td>
    <td>${l.action === 'login_success' ? '<span class="badge badge--teal">login_success</span>'
      : l.action === 'login_fail' ? '<span class="badge badge--amber">login_fail</span>'
      : l.action === 'delete' ? '<span class="badge badge--primary">delete</span>'
      : '<span class="badge badge--slate">update</span>'}</td>
    <td class="mono">${l.module}</td>
    <td class="small">${l.target}</td>
    <td class="mono">${l.ip}</td>
    <td>${l.time}</td>
  </tr>`).join('');

  const keyRows = m.apiKeys.map((k) => `
  <tr>
    <td class="cell-main">${k.name}</td>
    <td class="mono">${k.key}</td>
    <td>${k.owner}</td>
    <td class="mono">${k.scope}</td>
    <td>${k.lastUsed}</td>
    <td>${k.expires}</td>
    <td class="nowrap">
      <button class="btn btn--soft btn--sm" data-action="confirm" data-msg="重置密钥？旧密钥 24h 宽限后失效" data-done-msg="密钥已重置（演示）">重置</button>
      <button class="btn btn--ghost btn--sm" data-action="confirm" data-danger="1" data-msg="吊销密钥？调用方将立即失败" data-done-msg="密钥已吊销（演示）">吊销</button>
    </td>
  </tr>`).join('');

  const alertRows = m.alertRules.map((r) => `
  <tr>
    <td class="cell-main">${r.name}</td>
    <td class="mono">${r.condition}</td>
    <td>${r.level === 'critical' ? '<span class="badge badge--amber">严重</span>' : '<span class="badge badge--primary">警告</span>'}</td>
    <td>${r.channels}</td>
    <td><button class="switch" role="switch" aria-checked="${r.enabled}" data-action="toggle-switch"></button></td>
  </tr>`).join('');

  const setRows = m.settings.map((s) => `
  <tr><td style="width:200px" class="cell-main">${s.key}</td><td class="mono">${s.value}</td>
  <td style="width:80px"><button class="btn btn--ghost btn--sm" data-action="confirm" data-msg="修改「${s.key}」（system:settings 维护，本期维持 Mock）" data-done-msg="配置已保存（演示）">编辑</button></td></tr>`).join('');

  const MODULES = ['auth', 'user', 'role', 'permission', 'agent', 'model', 'prompt', 'knowledge', 'tool', 'conversation'];
  const ACTIONS = ['login_success', 'login_fail', 'create', 'update', 'delete'];

  const content = `
    ${pageHead('系统管理', '用户、角色、权限、审计与平台配置。写接口均需对应 system:* 权限码（system 码不做超管短路，实时查库判定）。',
      `<a class="btn btn--ghost" href="forbidden.html">${icon('shield')} 预览 403 无权限页</a>`)}

    <div class="card">
      <div class="tabs">
        <button class="tab active" data-action="tab" data-tab="users">用户</button>
        <button class="tab" data-action="tab" data-tab="roles">角色</button>
        <button class="tab" data-action="tab" data-tab="perms">权限</button>
        <button class="tab" data-action="tab" data-tab="audit">审计日志</button>
        <button class="tab" data-action="tab" data-tab="keys">API 密钥</button>
        <button class="tab" data-action="tab" data-tab="alerts">告警规则</button>
        <button class="tab" data-action="tab" data-tab="settings">系统配置</button>
      </div>

      <div data-tab-panel="users">
        <div class="toolbar">
          <input class="input" type="search" placeholder="搜索用户名 / 邮箱">
          <span class="spacer"></span>
          <button class="btn btn--primary btn--sm" data-action="confirm" data-msg="创建用户（密码长度 ≥ 8，system:user:manage）" data-done-msg="用户已创建（演示）">${icon('plus')} 创建用户</button>
        </div>
        <div class="table-wrap"><table class="data">
          <thead><tr><th>用户名</th><th>邮箱</th><th>角色</th><th>状态</th><th>最近登录</th><th>创建时间</th><th>操作</th></tr></thead>
          <tbody>${userRows}</tbody></table></div>
      </div>

      <div data-tab-panel="roles" style="display:none">
        <div class="toolbar"><span class="small" style="color:var(--ink-3)">4 个内置角色 is_system=true，不可删除（35002）；权限修改实时生效，用户无需重新登录。</span></div>
        <div class="table-wrap"><table class="data">
          <thead><tr><th>code</th><th>名称</th><th>说明</th><th>用户数</th><th>操作</th></tr></thead>
          <tbody>${roleRows}</tbody></table></div>
      </div>

      <div data-tab-panel="perms" style="display:none">
        <div class="toolbar">
          <input class="input" type="search" placeholder="搜索权限码">
          <select class="input"><option>全部模块</option><option>agent</option><option>model</option><option>prompt</option><option>knowledge</option><option>tool</option><option>conversation</option><option>analytics</option><option>system</option><option>assistant</option></select>
          <span class="spacer"></span><span class="muted small">V3 生效 ${m.permissions.filter((p) => !p.legacy).length} 个 · 遗留 ${m.permissions.filter((p) => p.legacy).length} 个</span>
        </div>
        <div class="table-wrap"><table class="data">
          <thead><tr><th>权限码</th><th>模块</th><th>标记</th><th>说明</th></tr></thead>
          <tbody>${permRows}</tbody></table></div>
      </div>

      <div data-tab-panel="audit" style="display:none">
        <div class="toolbar">
          <input class="input" type="search" placeholder="用户名">
          <select class="input"><option>全部模块</option>${MODULES.map((x) => `<option>${x}</option>`).join('')}</select>
          <select class="input"><option>全部操作</option>${ACTIONS.map((x) => `<option>${x}</option>`).join('')}</select>
          <select class="input" style="width:auto"><option>近 7 天</option><option>近 30 天</option></select>
          <span class="spacer"></span>
          <span class="badge badge--teal">已切换真实接口 GET /api/v1/audit-logs · system:audit:view</span>
        </div>
        <div class="table-wrap"><table class="data">
          <thead><tr><th>ID</th><th>用户</th><th>操作</th><th>模块</th><th>对象</th><th>IP</th><th>时间</th></tr></thead>
          <tbody>${auditRows}</tbody></table></div>
      </div>

      <div data-tab-panel="keys" style="display:none">
        <p class="small muted" style="margin-bottom:12px">存量 Mock 页（V3 §3.2：api-keys / alerts / settings 本期维持 Mock，不建表不建接口）。</p>
        <div class="table-wrap"><table class="data">
          <thead><tr><th>名称</th><th>密钥</th><th>负责人</th><th>范围</th><th>最近使用</th><th>过期</th><th>操作</th></tr></thead>
          <tbody>${keyRows}</tbody></table></div>
      </div>

      <div data-tab-panel="alerts" style="display:none">
        <p class="small muted" style="margin-bottom:12px">存量 Mock 页（本期不改造）。</p>
        <div class="table-wrap"><table class="data">
          <thead><tr><th>规则</th><th>条件</th><th>级别</th><th>通知渠道</th><th>启用</th></tr></thead>
          <tbody>${alertRows}</tbody></table></div>
      </div>

      <div data-tab-panel="settings" style="display:none">
        <p class="small muted" style="margin-bottom:12px">存量 Mock 页（本期不改造）。</p>
        <div class="table-wrap"><table class="data">
          <thead><tr><th>配置项</th><th>当前值</th><th>操作</th></tr></thead>
          <tbody>${setRows}</tbody></table></div>
      </div>
    </div>
  `;
  mountLayout({ crumb: ['系统', '系统管理'], title: '系统管理', active: 'system.html', content });
})();
