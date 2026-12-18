/* 工作台（/）— 登录后首页看板 */
(function () {
  const d = MOCK.dashboard;

  const statCards = d.stats
    .map(
      (s) => `
      <div class="stat">
        <div class="stat__label">${s.label}</div>
        <div class="stat__value">${s.value}${s.unit ? `<small>${s.unit}</small>` : ''}</div>
        <div class="stat__trend"><span class="${s.dir === 'up' ? 'up' : 'down'}">${icon(s.dir === 'up' ? 'arrow-up' : 'arrow-down')} ${s.trend}</span>${s.note}</div>
      </div>`
    )
    .join('');

  const trend = lineChart(
    [
      { name: '调用量', points: d.trends.map((t) => ({ x: t.d, v: t.calls })) },
      { name: 'Token（×10k）', points: d.trends.map((t) => ({ x: t.d, v: t.tokens })) },
    ],
    { w: 620, h: 220 }
  );

  const rank = rankList(d.topAgents);

  const alertRows = d.alerts
    .map(
      (a) => `
      <div class="row wrap" style="padding:11px 0;border-bottom:1px solid var(--line-soft)">
        <span class="badge badge--${a.level === 'critical' ? 'amber' : a.level === 'warning' ? 'primary' : 'slate'}">${
          a.level === 'critical' ? '严重' : a.level === 'warning' ? '警告' : '提示'
        }</span>
        <span style="flex:1;min-width:180px" class="small">${a.message}</span>
        <span class="muted small" style="white-space:nowrap">${a.time}</span>
      </div>`
    )
    .join('');

  const meters = meterRows(d.resources);

  const content = `
    ${pageHead('早上好，' + MOCK.currentUser.displayName, '以下为平台近 7 日运行概览（聚合只读，口径见 dashboard-plan §4.3）',
      `<a class="btn btn--ghost" href="analytics.html">${icon('chart')} 查看数据统计</a>
       <a class="btn btn--primary" href="agents.html">${icon('plus')} 创建 Agent</a>`)}

    <div class="stats-grid">${statCards}</div>

    <div class="grid-2">
      <div class="card">
        <div class="card__title">调用趋势<small class="muted">近 7 天 · 按自然日</small></div>
        <div class="card__desc">调用量与 Token 消耗走势，与「数据统计」页共用同一口径。</div>
        ${trend}
      </div>
      <div class="card">
        <div class="card__title">Agent 调用排行<small class="muted">近 7 日 Top5</small></div>
        <div class="card__desc">按调用量降序；点击条目可跳转 Agent 列表。</div>
        ${rank}
      </div>
    </div>

    <div class="grid-2 mt-0" style="margin-top:18px">
      <div class="card">
        <div class="card__title">近期告警<small class="muted">最多展示 5 条</small></div>
        <div class="card__desc">告警模块上线前由平台事件聚合，级别：提示 / 警告 / 严重。</div>
        <div>${alertRows}</div>
        <div class="row spread small muted" style="padding-top:12px">
          <span>共 ${d.alerts.length} 条未处理</span>
          <a href="system.html">查看告警规则 ${icon('chevron-right')}</a>
        </div>
      </div>
      <div class="card">
        <div class="card__title">资源使用率</div>
        <div class="card__desc">模型配额、索引与存储容量；超过 80% 时高亮提醒。</div>
        ${meters}
      </div>
    </div>
  `;

  mountLayout({
    crumb: ['概览', '工作台'],
    title: '工作台',
    active: 'index.html',
    content,
  });

  /* 排行条目可点跳 Agent 列表（原型演示） */
  document.querySelectorAll('.rank-item').forEach((el) => {
    el.style.cursor = 'pointer';
    el.addEventListener('click', () => (location.href = 'agents.html'));
  });
})();
