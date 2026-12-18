/* Agent 详情 — 基本信息 / 配置 / 运行状态 / 操作 */
(function () {
  const a = MOCK.agents[0]; // 智能客服助手（演示对象）
  const v = MOCK.agentVersions[0];

  const content = `
    ${pageHead(a.name, `Agent #${a.id} · 状态 ${a.status} · 创建者 ${a.owner}`,
    `
      <button class="btn btn--ghost" data-action="confirm" data-msg="停止该 Agent（agent:edit + 归属校验）" data-done-msg="Agent 已停止（演示）">${icon('pause')} 停止</button>
      <a class="btn btn--ghost" href="agent-test.html">${icon('zap')} 测试对话</a>
      <a class="btn btn--ghost" href="agent-monitor.html">${icon('activity')} 运行监控</a>
      <a class="btn btn--ghost" href="agent-create.html">${icon('pen')} 编辑</a>
      <a class="btn btn--primary" href="agent-versions.html">${icon('branch')} 版本管理</a>
    `)}

    <div class="grid-2">
      <div class="card">
        <div class="card__title">基本信息</div>
        <div class="form-grid" style="row-gap:18px;margin-top:6px">
          <div class="col-3"><div class="field mb-0"><label class="muted">名称</label><div class="cell-main">${a.name}</div></div></div>
          <div class="col-3"><div class="field mb-0"><label class="muted">类型</label><div>${a.type}</div></div></div>
          <div class="col-3"><div class="field mb-0"><label class="muted">状态</label><div>${badge('agent', a.status)}</div></div></div>
          <div class="col-3"><div class="field mb-0"><label class="muted">最新版本</label><div class="cell-main">${v.version} ${v.current ? '<span class="badge badge--primary">当前</span>' : ''}</div></div></div>
          <div class="col-6"><div class="field mb-0"><label class="muted">系统提示词（摘要）</label>
            <div class="card" style="padding:12px;background:var(--surface-2);font-size:12.5px;color:var(--ink-2)">你是「辰光」平台的智能客服代表。回答需引用客服知识库，禁止承诺无法兑现的时效；涉及退款先查询订单状态，超 48 小时未更新主动引导用户加急工单。</div>
          </div></div>
          <div class="col-6"><div class="field mb-0"><label class="muted">绑定资源</label>
            <div class="row wrap"><span class="badge badge--plain">${icon('cpu')} ${a.model}</span><span class="badge badge--plain">${icon('book')} ${a.kb}</span><span class="badge badge--plain">${icon('wrench')} 订单查询 · 工单创建</span></div>
          </div></div>
        </div>
        <div class="row spread small muted" style="margin-top:16px;padding-top:14px;border-top:1px solid var(--line-soft)">
          <span>更新于 ${a.updatedAt} · 由 ${a.owner} 维护</span>
          <span class="mono">id: ${a.id}</span>
        </div>
      </div>

      <div class="card">
        <div class="card__title">运行指标<small class="muted">近 7 日</small></div>
        <div class="stats-grid" style="grid-template-columns:1fr 1fr;margin-bottom:18px">
          <div class="stat"><div class="stat__label">调用量</div><div class="stat__value">${a.calls.toLocaleString()}</div><div class="stat__trend"><span class="up">${icon('arrow-up')} +9.4%</span> 较上周</div></div>
          <div class="stat"><div class="stat__label">成功率</div><div class="stat__value">${a.success}<small>%</small></div><div class="stat__trend"><span class="up">${icon('arrow-up')} +0.3pp</span> 较上周</div></div>
          <div class="stat"><div class="stat__label">平均延迟</div><div class="stat__value">${a.latency}</div><div class="stat__trend">P95 820ms</div></div>
          <div class="stat"><div class="stat__label">Token / 日</div><div class="stat__value">46<small>k</small></div><div class="stat__trend">平均 4.8k / 次</div></div>
        </div>
        ${lineChart([{ name: '调用量', points: [820, 940, 700, 1100, 1260, 980, 404].map((val, i) => ({ x: ['二','三','四','五','六','日','今'][i], v: val })) }], { w: 420, h: 160 })}
      </div>
    </div>

    <div class="card">
      <div class="card__title">版本时间线</div>
      <div class="card__desc">完整版本列表与回滚操作见版本管理页。</div>
      <div class="stack">
        ${MOCK.agentVersions.map((x) => `
          <div class="row spread wrap" style="padding:10px 12px;background:var(--surface-2);border-radius:var(--r-sm)">
            <div class="row"><b class="mono" style="font-size:13px">${x.version}</b>
              <span class="small">${x.note}</span>
              ${x.current ? '<span class="badge badge--primary">当前</span>' : ''}</div>
            <span class="muted small">${x.publisher} · ${x.time}</span>
          </div>`).join('')}
      </div>
    </div>
  `;

  mountLayout({ crumb: ['Agent 资源', 'Agent 管理', a.name], title: a.name, active: 'agents.html', content });
})();
