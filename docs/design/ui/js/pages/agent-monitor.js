/* Agent 运行监控 — 调用量 / 成功率 / 延迟 */
(function () {
  const a = MOCK.agents[0];
  const days = ['12-12','12-13','12-14','12-15','12-16','12-17','12-18'];
  const calls = [820, 940, 700, 1100, 1260, 980, 1284];
  const suc = [98.4, 97.9, 96.8, 98.1, 98.6, 97.5, 98.2];
  const p50 = [300, 290, 340, 280, 310, 330, 320];
  const p95 = [780, 820, 950, 800, 860, 830, 820];

  const content = `
    ${pageHead(a.name + ' · 运行监控', '只读视图（agent:list 即可见）· 数据窗口：近 7 日',
      `<a class="btn btn--ghost" href="agent-detail.html">${icon('chevron-left')} 返回详情</a>`)}

    <div class="stats-grid">
      <div class="stat"><div class="stat__label">调用量（7 日）</div><div class="stat__value">${calls.reduce((x, y) => x + y, 0).toLocaleString()}</div><div class="stat__trend"><span class="up">${icon('arrow-up')} +12.4%</span> 较上 7 日</div></div>
      <div class="stat"><div class="stat__label">成功率（7 日）</div><div class="stat__value">97.8<small>%</small></div><div class="stat__trend">目标 ≥ 95%</div></div>
      <div class="stat"><div class="stat__label">平均延迟 P50</div><div class="stat__value">320<small>ms</small></div><div class="stat__trend">P95 820ms</div></div>
      <div class="stat"><div class="stat__label">Token 消耗</div><div class="stat__value">5.4<small>M</small></div><div class="stat__trend">约 ¥18.2 / 7 日</div></div>
    </div>

    <div class="grid-3">
      <div class="card mb-0"><div class="card__title">调用量</div><div class="card__desc">按自然日</div>
        ${barChart(days.map((d, i) => ({ label: d, value: calls[i], valueLabel: calls[i] })), { legend: [{ name: '调用次数', color: 'var(--primary)' }] })}
      </div>
      <div class="card mb-0"><div class="card__title">成功率</div><div class="card__desc">目标 ≥ 95%</div>
        ${lineChart([{ name: '成功率 %', points: days.map((d, i) => ({ x: d, v: suc[i] })) }], { w: 360, h: 200 })}
      </div>
      <div class="card mb-0"><div class="card__title">延迟（ms）</div><div class="card__desc">P50 与 P95</div>
        ${lineChart([
          { name: 'P50', points: days.map((d, i) => ({ x: d, v: p50[i] })) },
          { name: 'P95', points: days.map((d, i) => ({ x: d, v: p95[i] })) },
        ], { w: 360, h: 200 })}
      </div>
    </div>

    <div class="card" style="margin-top:18px">
      <div class="card__title">近期异常调用</div>
      <div class="card__desc">status=error 的轮次抽样，点击行可跳转对话日志。</div>
      <div class="table-wrap">
        <table class="data">
          <thead><tr><th>会话</th><th>错误</th><th>耗时</th><th>模型</th><th>时间</th><th>操作</th></tr></thead>
          <tbody>
            <tr><td class="mono cell-main">conv-1019</td><td>工具调用超时：订单查询 60s</td><td class="mono">60,204ms</td><td class="mono">gpt-4o</td><td>昨天 16:11</td><td><a class="btn btn--ghost btn--sm" href="conversation-detail.html">${icon('message')} 查看</a></td></tr>
            <tr><td class="mono cell-main">conv-1014</td><td>模型响应 429：速率限制</td><td class="mono">1,980ms</td><td class="mono">gpt-4o</td><td>前天 10:02</td><td><a class="btn btn--ghost btn--sm" href="conversation-detail.html">${icon('message')} 查看</a></td></tr>
          </tbody>
        </table>
      </div>
    </div>
  `;
  mountLayout({ crumb: ['Agent 资源', 'Agent 管理', a.name, '监控'], title: '运行监控', active: 'agents.html', content });
})();
