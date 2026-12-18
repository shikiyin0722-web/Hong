/* 测试对话 — 对话式调试（前端占位 / Mock 流式） */
(function () {
  const a = MOCK.agents[0];
  const canned = [
    '您好，我是「智能客服助手」。可以帮您查询订单状态、说明退款政策或创建加急工单。请问需要什么帮助？',
    '已为您查询：订单 SO-20261215-0092 已于 12-15 发出，当前位于杭州转运中心，预计明天 18:00 前送达。',
    '好的。若 48 小时内物流无更新，请回复“申请工单”，我会为您创建加急工单并同步客服专员。',
  ];

  const flow = `
    <div class="chat-flow" id="chatFlow" style="flex:1">
      <div class="msg msg--user">帮我查一下订单 SO-20261215-0092 的物流状态</div>
      <div class="msg msg--assistant">
        已为您查询：订单 SO-20261215-0092 已于 12-15 从上海仓发出，当前位于杭州转运中心，预计明天 18:00 前送达。
        <div class="msg__meta">${icon('clock')} 4.2s · gpt-4o · 820 / 460 tokens</div>
      </div>
      <div class="msg msg--user">如果延迟了怎么办？</div>
      <div class="msg msg--assistant" id="typing"></div>
    </div>`;

  const content = `
    ${pageHead('测试对话 · ' + a.name, `调试当前版本 ${MOCK.agentVersions[0].version} · 测试结果不落库，仅 owner 与超管可见（agent:test）`,
      `<a class="btn btn--ghost" href="agent-detail.html">${icon('chevron-left')} 详情</a>`)}

    <div class="grid-2" style="grid-template-columns:1.5fr 1fr;align-items:stretch">
      <div class="card" style="display:flex;flex-direction:column;min-height:460px">
        <div class="card__title">对话调试<small class="muted">Mock 流式响应</small></div>
        <div style="display:flex;flex-direction:column;flex:1">
          ${flow}
          <div class="row" style="margin-top:16px;gap:8px">
            <input class="input" id="qaInput" placeholder="输入消息，Enter 发送…" style="flex:1">
            <button class="btn btn--primary" id="qaSend">${icon('send')} 发送</button>
          </div>
        </div>
      </div>

      <div class="stack">
        <div class="card mb-0">
          <div class="card__title">调试参数</div>
          <div class="form-grid">
            <div class="field col-6"><label>测试版本</label><select class="input"><option>v3（当前）</option><option>v2</option><option>v1</option></select></div>
            <div class="field col-6"><label>模拟用户</label><input class="input" value="测试用户-001"></div>
            <div class="field col-12"><label>初始上下文</label><textarea class="input" style="min-height:64px" placeholder="可选：预置 customer_name、order_id…">order_id=SO-20261215-0092</textarea></div>
          </div>
          <div class="row spread small" style="padding-top:10px;border-top:1px solid var(--line-soft)">
            <label class="check-row"><input type="checkbox" checked> 显示 Trace 步骤</label>
            <label class="check-row"><input type="checkbox"> 流式输出</label>
          </div>
        </div>
        <div class="card mb-0">
          <div class="card__title">本次调用<small class="muted">最近一次回复</small></div>
          <div class="trace-box">
            <div class="trace-box__head"><span>Trace 链路</span><span class="mono">gpt-4o</span></div>
            <div class="trace-steps">
              <span class="trace-step">receive <i>12ms</i></span>
              <span class="trace-step">tool_call 订单查询 <i>148ms</i></span>
              <span class="trace-step">llm_call <i>860ms</i></span>
              <span class="trace-step">response <i>20ms</i></span>
            </div>
            <div class="trace-box__foot"><span>输入 820</span><span>输出 460</span><span>耗时 1,240ms</span></div>
          </div>
          <p class="small muted" style="margin-top:12px">本页面为前端占位（V3 现状），后端 test 接口上线后自动切换真实调用。</p>
        </div>
      </div>
    </div>
  `;

  mountLayout({ crumb: ['Agent 资源', 'Agent 管理', a.name, '测试'], title: '测试对话', active: 'agents.html', content });

  /* Mock 流式打字演示 */
  const target = document.getElementById('typing');
  const text = canned[2];
  let i = 0;
  const timer = setInterval(() => {
    i += 3;
    target.textContent = text.slice(0, i) + (i < text.length ? ' ▍' : '');
    if (i >= text.length) {
      clearInterval(timer);
      target.textContent = text;
      target.insertAdjacentHTML('beforeend', `<div class="msg__meta">${icon('clock')} 2.6s · gpt-4o · 610 / 380 tokens</div>`);
      target.insertAdjacentHTML('beforeend', `<button class="btn btn--ghost btn--sm" style="margin-top:8px" data-act="trace">${icon('activity')} 查看 Trace</button>`);
    }
  }, 40);
  target.addEventListener('click', (e) => {
    if (e.target.dataset.act === 'trace' || e.target.closest('[data-act="trace"]')) {
      e.stopPropagation();
      toast('Trace 已展示在右侧面板（演示）');
    }
  });

  document.getElementById('qaSend').addEventListener('click', sendMsg);
  document.getElementById('qaInput').addEventListener('keydown', (e) => {
    if (e.key === 'Enter') sendMsg();
  });
  function sendMsg() {
    const inp = document.getElementById('qaInput');
    const v = inp.value.trim();
    if (!v) return;
    const flowEl = document.getElementById('chatFlow');
    flowEl.insertAdjacentHTML('beforeend', `<div class="msg msg--user">${v.replace(/</g, '&lt;')}</div>`);
    inp.value = '';
    const reply = document.createElement('div');
    reply.className = 'msg msg--assistant';
    reply.textContent = '（Mock 响应）收到：' + v;
    flowEl.appendChild(reply);
    reply.scrollIntoView({ behavior: 'smooth' });
  }
})();
