/* 对话日志 · 会话详情 — 轮次对话流 + Trace + 标注面板 */
(function () {
  const d = MOCK.conversationDetail;

  const turns = d.turns.map((t, i) => {
    if (t.role === 'user') {
      return `<div class="msg msg--user">${t.text}<div class="msg__meta">${icon('user')} ${d.meta.user} · ${t.time}</div></div>`;
    }
    const tr = t.trace
      ? `
      <button class="btn btn--ghost btn--sm" style="margin-top:8px" data-trace-btn data-i="${i}">${icon('activity')} 查看 Trace</button>
      <div class="trace-box" id="traceBox${i}" style="display:none;margin-top:8px">
        <div class="trace-box__head"><span>Trace 链路（TurnTraceRead）</span><span class="mono">${t.trace.model}</span></div>
        <div class="trace-steps">${t.trace.steps.map((s) => `<span class="trace-step">${s}</span>`).join('')}</div>
        <div class="trace-box__foot"><span>输入 ${t.trace.in}</span><span>输出 ${t.trace.out}</span><span>耗时 ${t.trace.dur}</span></div>
      </div>`
      : '';
    return `<div class="msg msg--assistant">${t.text}
      <div class="msg__meta">${icon('bot')} ${d.meta.agent} · ${t.time}</div>${tr}</div>`;
  }).join('');

  const ann = d.annotation;

  const content = `
    ${pageHead('会话 ' + d.meta.id + ' · ' + d.meta.agent, `用户 ${d.meta.user} · ${d.meta.started} · 共 ${d.meta.turns} 轮 · ${d.meta.tokens.toLocaleString()} tokens · ${d.meta.cost}`,
      `<a class="btn btn--ghost" href="conversations.html">${icon('chevron-left')} 返回列表</a>
       <button class="btn btn--ghost" data-action="confirm" data-msg="导出 JSON（conversation:export）" data-done-msg="JSON 已导出（演示）">${icon('download')} 导出 JSON</button>
       <button class="btn btn--primary" data-action="confirm" data-msg="导出 TXT（conversation:export）" data-done-msg="TXT 已导出（演示）">${icon('download')} 导出 TXT</button>`)}

    <div class="grid-2" style="grid-template-columns:1.5fr 1fr;align-items:start">
      <div class="card">
        <div class="card__title">对话流<small class="muted">点击「查看 Trace」展开调用链路</small></div>
        <div class="chat-flow" style="margin-top:14px">${turns}</div>
      </div>

      <div class="stack">
        <div class="card mb-0">
          <div class="card__title">会话标注</div>
          <div class="card__desc">人工标注面板；viewer 只读，写入需相应权限码。</div>
          <div class="field"><label>满意度</label>
            <div class="row" style="color:var(--amber);font-size:18px;letter-spacing:3px">${'★'.repeat(ann.score)}${'☆'.repeat(5 - ann.score)}
              <span class="small muted" style="letter-spacing:0;margin-left:8px">${ann.score} / 5</span></div>
          </div>
          <div class="field"><label>标签</label>
            <div class="row wrap">${ann.tags.map((t) => `<span class="badge badge--plain">${icon('tag')} ${t}</span>`).join('')}</div>
          </div>
          <div class="field"><label>备注</label><textarea class="input" style="min-height:64px">${ann.note}</textarea></div>
          <div class="row spread small muted">
            <span>标注人 ${ann.annotator} · ${ann.time}</span>
            <button class="btn btn--soft btn--sm" data-action="confirm" data-msg="保存标注更新（conversation 写操作需权限码）" data-done-msg="标注已保存（演示）">保存</button>
          </div>
        </div>

        <div class="card mb-0">
          <div class="card__title">会话概要</div>
          <div class="form-grid">
            <div class="col-6"><div class="field mb-0"><label class="muted">状态</label><div>${badge('conv', 'completed')}</div></div></div>
            <div class="col-6"><div class="field mb-0"><label class="muted">满意度</label><div>${badge('sentiment', d.meta.sentiment)}</div></div></div>
            <div class="col-6"><div class="field mb-0"><label class="muted">总 Token</label><div class="mono">${d.meta.tokens.toLocaleString()}</div></div></div>
            <div class="col-6"><div class="field mb-0"><label class="muted">总成本</label><div class="mono">${d.meta.cost}</div></div></div>
          </div>
        </div>
      </div>
    </div>
  `;
  mountLayout({ crumb: ['分析与审计', '对话日志', d.meta.id], title: '会话详情', active: 'conversations.html', content });

  document.querySelectorAll('[data-trace-btn]').forEach((b) => {
    b.addEventListener('click', (e) => {
      e.stopPropagation();
      const box = document.getElementById('traceBox' + b.dataset.i);
      box.style.display = box.style.display === 'none' ? '' : 'none';
    });
  });
})();
