/* Agent 管理 — 列表（卡片/表格切换 + 筛选 + 权限显隐） */
(function () {
  const list = MOCK.agents;
  const canEdit = true; // 当前演示用户为超管
  const statusOpts = ['全部状态', '运行中', '已停止', '异常', '草稿'];
  const typeOpts = ['全部类型', '对话型', '分析型', '工作流', '创作型', '专业型'];

  const filterBar = `
  <div class="toolbar">
    <input class="input" type="search" id="agentKw" placeholder="搜索名称 / 模型 / 创建者">
    <select class="input" id="fStatus">${statusOpts.map((o) => `<option>${o}</option>`).join('')}</select>
    <select class="input" id="fType">${typeOpts.map((o) => `<option>${o}</option>`).join('')}</select>
    <span class="spacer"></span>
    <button class="btn btn--ghost btn--sm" id="viewCards">${icon('layers')} 卡片</button>
    <button class="btn btn--soft btn--sm" id="viewTable">${icon('sliders')} 表格</button>
  </div>`;

  const cards = (rows) => `
  <div class="grid-3" style="gap:16px">
    ${rows
      .map(
        (a) => `
      <a class="card agent-card" href="agent-detail.html">
        <div class="row spread">
          <div class="row"><b style="font-size:14.5px">${a.name}</b> ${badge('agent', a.status)}</div>
        </div>
        <p class="small muted" style="margin:8px 0 12px">${a.type} · 模型 ${a.model}</p>
        <div class="row spread small">
          <span class="muted">近 7 日调用 <b style="color:var(--ink)">${a.calls.toLocaleString()}</b></span>
          <span class="muted">成功率 ${a.success || '—'}%</span>
        </div>
        <div class="row spread small" style="margin-top:10px;padding-top:10px;border-top:1px solid var(--line-soft)">
          <span class="muted">创建者 ${a.owner}</span>
          <span class="muted">${a.updatedAt}</span>
        </div>
      </a>`
      )
      .join('')}
  </div>`;

  const table = (rows) => `
  <div class="table-wrap">
    <table class="data">
      <thead><tr>
        <th>名称</th><th>类型</th><th>模型</th><th>状态</th><th>近 7 日调用</th><th>成功率</th><th>平均延迟</th><th>创建者</th><th>操作</th>
      </tr></thead>
      <tbody>
        ${rows
          .map(
            (a) => `
        <tr data-href="agent-detail.html">
          <td class="cell-main"><a href="agent-detail.html" style="color:var(--primary-600);font-weight:600">${a.name}</a>
            <div class="small muted">知识库：${a.kb}</div></td>
          <td>${a.type}</td>
          <td class="mono">${a.model}</td>
          <td>${badge('agent', a.status)}</td>
          <td class="mono">${a.calls.toLocaleString()}</td>
          <td>${a.success ? a.success + '%' : '—'}</td>
          <td class="mono">${a.latency}</td>
          <td>${a.owner}</td>
          <td class="nowrap">
            ${canEdit ? `
              <button class="btn btn--ghost btn--sm" data-action="confirm" data-msg="${a.status === 'active' ? '停止' : '启动'}「${a.name}」（agent:edit + 归属校验）" data-done-msg="已${a.status === 'active' ? '停止' : '启动'}（演示）">${a.status === 'active' ? icon('pause') : icon('play')}</button>
              <a class="btn btn--ghost btn--sm" href="agent-test.html">${icon('zap')} 测试</a>
              <a class="btn btn--ghost btn--sm" href="agent-versions.html">${icon('branch')} 版本</a>` : ''}
            <a class="btn btn--ghost btn--sm" href="agent-detail.html">${icon('chevron-right')}</a>
          </td>
        </tr>`
          )
          .join('')}
      </tbody>
    </table>
  </div>`;

  const content = `
    ${pageHead('Agent 管理', 'Agent 全生命周期：创建、启停、发布、版本与监控。写操作受「权限码 + 对象归属」两层约束。',
      canEdit
        ? `<a class="btn btn--primary" href="agent-create.html">${icon('plus')} 创建 Agent</a>`
        : '')}

    <div class="card">
      ${filterBar}
      <div id="agentCards">${cards(list)}</div>
      <div id="agentTable" style="display:none">${table(list)}</div>
      ${pagerHtml(list.length, 1, 10)}
    </div>

    <div class="card">
      <div class="card__title">操作与权限说明</div>
      <div class="card__desc">本页按钮按权限码 + 归属渲染（V3 §5.2.6）：</div>
      <div class="small" style="display:flex;flex-direction:column;gap:8px;color:var(--ink-2)">
        <span>· <b>创建</b>：需 <code class="mono">agent:create</code>；新资源 created_by 记为当前用户。</span>
        <span>· <b>启停 / 编辑 / 删除 / 发布 / 回滚</b>：需对应权限码，且仅 owner 或超管可操作（非 owner 显示灰色禁用态，Tooltip「仅创建者或管理员可操作」）。</span>
        <span>· <b>测试</b>：需 <code class="mono">agent:test</code>；<b>版本 / 监控</b> 为只读，viewer 可见。</span>
      </div>
    </div>
  `;

  mountLayout({ crumb: ['Agent 资源', 'Agent 管理'], title: 'Agent 管理', active: 'agents.html', content });

  /* 卡片 / 表格切换 */
  const vCards = document.getElementById('viewCards');
  const vTable = document.getElementById('viewTable');
  const elCards = document.getElementById('agentCards');
  const elTable = document.getElementById('agentTable');
  function switchView(table) {
    elCards.style.display = table ? 'none' : '';
    elTable.style.display = table ? '' : 'none';
    vCards.className = 'btn btn--ghost btn--sm';
    vTable.className = 'btn ' + (table ? 'btn--soft' : 'btn--ghost') + ' btn--sm';
  }
  vCards.addEventListener('click', () => switchView(false));
  vTable.addEventListener('click', () => switchView(true));

  /* 筛选（演示：纯前端过滤当前数据） */
  function applyFilters() {
    const kw = document.getElementById('agentKw').value.trim();
    const st = document.getElementById('fStatus').value;
    const ty = document.getElementById('fType').value;
    const filtered = list.filter((a) => {
      if (kw && !(`${a.name} ${a.model} ${a.owner}`.includes(kw))) return false;
      if (st !== '全部状态' && ({ active: '运行中', inactive: '已停止', error: '异常', draft: '草稿' }[a.status] !== st)) return false;
      if (ty !== '全部类型' && a.type !== ty) return false;
      return true;
    });
    elCards.innerHTML = filtered.length ? cards(filtered) : emptyHtml('没有匹配的 Agent，试试调整筛选条件。');
    elTable.innerHTML = filtered.length ? table(filtered) : emptyHtml('没有匹配的 Agent。');
  }
  function emptyHtml(t) {
    return `<div class="empty">${icon('search')}<br><span style="padding-top:8px">${t}</span></div>`;
  }
  ['agentKw'].forEach((id) => document.getElementById(id).addEventListener('input', applyFilters));
  ['fStatus', 'fType'].forEach((id) => document.getElementById(id).addEventListener('change', applyFilters));
})();
