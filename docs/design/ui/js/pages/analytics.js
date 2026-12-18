/* 数据统计 — 用量 / 成本 / 效果评估 */
(function () {
  const a = MOCK.analytics;

  const ov = a.overview.map((s) => `
  <div class="stat"><div class="stat__label">${s.label}</div><div class="stat__value">${s.value}${s.unit ? `<small>${s.unit}</small>` : ''}</div>
  <div class="stat__trend"><span class="${s.dir}">${icon(s.dir === 'up' ? 'arrow-up' : 'arrow-down')} ${s.trend}%</span> 较上期</div></div>`).join('');

  const trend = lineChart(
    [
      { name: '调用量', points: a.dailyTrend.map((t) => ({ x: t.d, v: t.calls })) },
      { name: 'Token（万）', points: a.dailyTrend.map((t) => ({ x: t.d, v: t.tokens })) },
    ],
    { w: 620, h: 220 }
  );

  const rank = rankList(a.topAgents.map((t) => ({ name: t.name, calls: t.calls, success: t.success })));

  const modelDonut = donut(
    a.modelDist.map((x) => ({ ...x })),
    { center: 'Token 分布' }
  );

  const costStack = barChart(
    a.costDaily.map((d) => ({ label: d.d, value: d.llm + d.tool + d.store, valueLabel: '¥' + (d.llm + d.tool + d.store) })),
    { legend: [
      { name: 'LLM 调用', color: 'var(--primary)' },
      { name: '工具', color: 'var(--teal)' },
      { name: '存储', color: 'var(--slate)' },
    ] }
  );

  const ev = a.evaluation;
  const evalTable = ev.byAgent
    .map(
      (x) => `
  <tr>
    <td class="cell-main"><span style="color:var(--primary-600);font-weight:600">${x.name}</span></td>
    <td class="mono">${x.score}</td>
    <td class="mono">${x.samples.toLocaleString()}</td>
    <td style="min-width:140px"><div class="meter ${x.score < 4 ? 'meter--amber' : ''}"><i style="width:${Math.round((x.score / 5) * 100)}%"></i></div></td>
  </tr>`
    )
    .join('');
  const hotQ = ev.hotQuestions
    .map((q, i) => `<div class="rank-item"><div class="rank-top"><span class="rank-num">${i + 1}</span><b>${q}</b></div></div>`)
    .join('');

  const content = `
    ${pageHead('数据统计', '全部数据需 analytics:view 权限码；口径与工作台一致（Asia/Shanghai 自然日）。',
      `<select class="input" style="width:auto"><option>近 7 天</option><option>近 30 天</option><option>近 90 天</option></select>
       <button class="btn btn--ghost" data-action="confirm" data-msg="导出统计报表（47001/47002 校验报表类型与格式）" data-done-msg="报表已导出（演示）">${icon('download')} 导出报表</button>`)}

    <div class="stats-grid">${ov}</div>

    <div class="grid-2">
      <div class="card"><div class="card__title">日调用趋势<small class="muted">近 7 天</small></div><div class="card__desc">与 /dashboard/trends 同一数据源，按自然日聚合。</div>${trend}</div>
      <div class="card"><div class="card__title">按 Agent 排行</div><div class="card__desc">调用量 Top5，附成功率。</div>${rank}</div>
    </div>

    <div class="grid-2" style="margin-top:18px">
      <div class="card"><div class="card__title">模型 Token 分布</div><div class="card__desc">按模型聚合（占 Token 总量 %）。</div>${modelDonut}</div>
      <div class="card"><div class="card__title">成本构成（日）<small class="muted">单位：元</small></div><div class="card__desc">LLM / 工具 / 存储堆叠，含环比；预测与告警阈值二期补充。</div>${costStack}</div>
    </div>

    <div class="card" style="margin-top:18px">
      <div class="card__title">效果评估</div>
      <div class="card__desc">基于会话标注（评分 1-5、标签、转人工率）。</div>
      <div class="grid-2" style="align-items:start">
        <div>
          <div class="row" style="gap:28px;margin:14px 0 18px">
            <div style="text-align:center">
              <b style="font-size:42px;letter-spacing:-1px;color:var(--primary)">${ev.avg}</b>
              <div class="muted small">平均满意度分</div>
            </div>
            <div style="flex:1;display:flex;flex-direction:column;gap:10px;min-width:220px">
              <div><div class="row spread small" style="margin-bottom:4px"><span>正面</span><b>${ev.pos}%</b></div><div class="meter"><i style="width:${ev.pos}%"></i></div></div>
              <div><div class="row spread small" style="margin-bottom:4px"><span>中性</span><b>${ev.mid}%</b></div><div class="meter" style="height:7px"><i style="width:${ev.mid}%;background:var(--slate)"></i></div></div>
              <div><div class="row spread small" style="margin-bottom:4px"><span>负面</span><b>${ev.neg}%</b></div><div class="meter meter--amber"><i style="width:${ev.neg}%"></i></div></div>
            </div>
          </div>
          <div class="table-wrap">
            <table class="data"><thead><tr><th>Agent</th><th>均分</th><th>样本数</th><th>评分水位</th></tr></thead><tbody>${evalTable}</tbody></table>
          </div>
        </div>
        <div>
          <div class="card__title">高频问题 Top5</div>
          <div class="card__desc">近 30 天会话首轮问题聚类。</div>
          <div class="rank-list">${hotQ}</div>
          <div class="card mb-0" style="margin-top:16px;background:var(--primary-tint);border-color:var(--primary-soft)">
            <div class="small" style="color:var(--ink-2)"><b style="color:var(--ink)">改进建议</b>：「合同审查助手」均分 3.7 低于 4.0 基线，主要失分项为引用缺失，建议补充法务合同库分段并开启引用展示。</div>
          </div>
        </div>
      </div>
    </div>
  `;
  mountLayout({ crumb: ['分析与审计', '数据统计'], title: '数据统计', active: 'analytics.html', content });
})();
