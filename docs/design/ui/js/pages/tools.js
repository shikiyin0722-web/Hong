/* 工具管理 — 工具列表 + 详情 */
(function () {
  const m = MOCK;

  const toolRows = m.tools.map((t) => `
  <tr>
    <td class="cell-main"><b>${t.name}</b>
      <div class="small muted">${t.desc}</div></td>
    <td class="mono">${t.type}</td>
    <td>${badge('tool', t.status)}</td>
    <td class="mono">${t.calls.toLocaleString()}</td>
    <td>${t.success}%</td>
    <td class="mono">${t.latency}</td>
    <td class="nowrap">
      <button class="switch" role="switch" aria-checked="${t.status === 'enabled'}" data-action="toggle-switch" title="启用 / 禁用（tool:edit + 归属）"></button>
      <button class="btn btn--soft btn--sm" data-action="confirm" data-msg="调用一次「${t.name}」进行连通性测试（tool:test）" data-done-msg="测试通过（演示）">测试</button>
      <button class="btn btn--ghost btn--sm" data-action="confirm" data-danger="1" data-msg="删除工具将同步解绑 Agent 引用（tool:delete），确认？" data-done-msg="工具已删除（演示）">${icon('trash')}</button>
    </td>
  </tr>`).join('');

  const content = `
    ${pageHead('工具管理', 'HTTP API / 内置 / 自定义函数三类工具的注册、启停与连通测试。',
      `<button class="btn btn--primary" data-action="confirm" data-msg="注册工具（tool:create）：名称 / 描述 / 类型 / 配置 / Function Calling 定义（JSON）" data-done-msg="注册工具（演示）">${icon('plus')} 注册工具</button>`)}

    <div class="card">
      <div class="toolbar">
        <input class="input" type="search" placeholder="搜索工具名称">
        <select class="input"><option>全部类型</option><option>builtin</option><option>http_api</option><option>custom_function</option></select>
        <select class="input"><option>全部状态</option><option>已启用</option><option>已禁用</option><option>异常</option></select>
        <span class="spacer"></span><span class="muted small">共 ${m.tools.length} 个工具</span>
      </div>
      <div class="table-wrap">
        <table class="data">
          <thead><tr><th>工具 / 说明</th><th>类型</th><th>状态</th><th>近 7 日调用</th><th>成功率</th><th>平均延迟</th><th>操作</th></tr></thead>
          <tbody>${toolRows}</tbody>
        </table>
      </div>
      ${pagerHtml(m.tools.length, 1, 10)}
    </div>

    <div class="card">
      <div class="card__title">工具详情 · 订单查询</div>
      <div class="card__desc">http_api · POST /api/order/status · 密钥已配置</div>
      <div class="form-grid" style="row-gap:14px">
        <div class="col-4">
          <div class="row spread small muted"><span>近 7 日调用</span><b class="mono" style="color:var(--ink)">1,860</b></div>
          <div class="row spread small muted" style="margin-top:8px"><span>成功率</span><b class="mono" style="color:var(--teal)">99.2%</b></div>
          <div class="row spread small muted" style="margin-top:8px"><span>平均延迟</span><b class="mono" style="color:var(--ink)">180ms</b></div>
        </div>
        <div class="col-8">
          <div class="field mb-0"><label>Function Calling 定义（JSON）</label>
          <pre class="code-block">{"name":"order_status","description":"查询订单当前状态与物流节点",
"parameters":{"type":"object","properties":{"order_id":{"type":"string"}},
"required":["order_id"]}}</pre>
          </div>
        </div>
      </div>
      <div class="form-actions">
        <button class="btn btn--primary" data-action="confirm" data-msg="对「订单查询」执行一次真实调用测试（tool:test）" data-done-msg="测试成功：200 OK · 142ms（演示）">${icon('zap')} 发起测试</button>
        <button class="btn btn--ghost" data-action="confirm" data-msg="编辑工具配置（tool:edit + 归属）" data-done-msg="配置已保存（演示）">${icon('pen')} 编辑</button>
      </div>
    </div>
  `;
  mountLayout({ crumb: ['Agent 资源', '工具管理'], title: '工具管理', active: 'tools.html', content });
})();
