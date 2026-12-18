/* 对话日志 — 会话列表 */
(function () {
  const m = MOCK;

  const cRows = m.conversations.map((c) => `
  <tr data-href="conversation-detail.html">
    <td class="mono cell-main">${c.id}</td>
    <td><span style="color:var(--primary-600);font-weight:600">${c.agent}</span></td>
    <td>${c.user}</td>
    <td>${badge('conv', c.status)}</td>
    <td class="mono">${c.turns}</td>
    <td class="mono">${c.tokens.toLocaleString()}</td>
    <td class="mono">${c.cost}</td>
    <td>${badge('sentiment', c.sentiment)}</td>
    <td>${c.started}</td>
  </tr>`).join('');

  const content = `
    ${pageHead('对话日志', '全平台会话检索与标注；导出需 conversation:export，读放开（viewer 可见全部会话）。',
      `<button class="btn btn--ghost" data-action="confirm" data-msg="导出当前筛选结果（JSON / TXT，conversation:export）" data-done-msg="导出任务已创建（演示）">${icon('download')} 导出</button>
       <a class="btn btn--primary" href="conversation-detail.html">${icon('message')} 查看示例会话</a>`)}

    <div class="card">
      <div class="toolbar">
        <input class="input" type="search" placeholder="会话 ID / 用户 / Agent">
        <select class="input"><option>全部 Agent</option><option>智能客服助手</option><option>数据分析员</option><option>代码评审专家</option><option>运营文案生成器</option></select>
        <select class="input"><option>全部状态</option><option>已完成</option><option>进行中</option><option>异常</option></select>
        <select class="input"><option>全部满意度</option><option>正面</option><option>中性</option><option>负面</option></select>
        <select class="input" style="width:auto"><option>近 7 天</option><option>近 30 天</option><option>全部</option></select>
        <span class="spacer"></span><span class="muted small">共 ${m.conversations.length} 条</span>
      </div>
      <div class="table-wrap">
        <table class="data">
          <thead><tr><th>会话 ID</th><th>Agent</th><th>用户</th><th>状态</th><th>轮次</th><th>Token</th><th>成本</th><th>满意度</th><th>开始时间</th></tr></thead>
          <tbody>${cRows}</tbody>
        </table>
      </div>
      ${pagerHtml(m.conversations.length, 1, 10)}
      <p class="small muted" style="margin-top:10px">后端接口待建（conversation-plan §2，46001~46003 规划错误码）；前端契约已定义，Mock 模式全放行。</p>
    </div>
  `;
  mountLayout({ crumb: ['分析与审计', '对话日志'], title: '对话日志', active: 'conversations.html', content });
})();
