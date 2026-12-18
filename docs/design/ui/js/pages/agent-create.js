/* 创建 / 编辑 Agent — 表单 */
(function () {
  const m = MOCK;
  const modelOpts = m.models.map((x) => `<option>${x.name}</option>`).join('');
  const kbOpts = ['— 不绑定 —'].concat(m.knowledge.map((k) => k.name)).map((x) => `<option>${x}</option>`).join('');
  const toolOpts = m.tools.map((t) => `<label class="check-row"><input type="checkbox" ${t.status === 'enabled' ? 'checked' : ''}> ${t.name}</label>`).join('');

  const content = `
    ${pageHead('创建 Agent', '名称、模型与系统提示词为必填；绑定知识库与工具按场景选择。',
      `<a class="btn btn--ghost" href="agents.html">${icon('chevron-left')} 返回列表</a>`)}

    <div class="grid-2" style="grid-template-columns: 1.4fr 1fr">
      <div class="card">
        <div class="card__title">基础信息</div>
        <div class="form-grid">
          <div class="field col-6"><label>名称 <span style="color:var(--amber)">*</span></label><input class="input" value="智能客服助手 v2"></div>
          <div class="field col-6"><label>类型</label><select class="input"><option>对话型</option><option>分析型</option><option>工作流</option><option>创作型</option><option>专业型</option></select></div>
          <div class="field col-12"><label>描述</label><textarea class="input">面向 C 端用户的一线客服机器人，覆盖订单、退款、物流三类高频问题；引用客服知识库回答。</textarea></div>
          <div class="field col-12"><label>系统提示词 <span style="color:var(--amber)">*</span></label>
            <textarea class="input" style="min-height:150px;font-family:var(--font-mono);font-size:12.5px" placeholder="例如：你是辰光平台的智能客服代表…">{{variables}} 支持占位变量</textarea>
            <span class="hint">可用变量：{{customer_name}}、{{order_id}}、{{kb_context}}；保存时自动校验未声明变量。</span>
          </div>
        </div>
      </div>

      <div class="stack">
        <div class="card mb-0">
          <div class="card__title">模型与资源绑定</div>
          <div class="form-grid">
            <div class="field col-6"><label>默认模型</label><select class="input">${modelOpts}</select></div>
            <div class="field col-6"><label>知识库</label><select class="input">${kbOpts}</select></div>
            <div class="field col-12" style="margin-bottom:4px"><label>工具</label>
              <div style="display:flex;flex-direction:column;gap:8px">${toolOpts}</div>
            </div>
          </div>
        </div>
        <div class="card mb-0">
          <div class="card__title">运行参数</div>
          <div class="form-grid">
            <div class="field col-6"><label>温度</label><input class="input" value="0.4"></div>
            <div class="field col-6"><label>最大输出 Token</label><input class="input" value="2048"></div>
            <div class="field col-6"><label>超时（秒）</label><input class="input" value="60"></div>
            <div class="field col-6"><label>重试次数</label><input class="input" value="2"></div>
            <div class="col-12"><label class="check-row"><input type="checkbox" checked> 创建后自动发布为 v1</label></div>
          </div>
          <div class="form-actions">
            <button class="btn btn--primary" data-action="confirm" data-msg="创建 Agent「智能客服助手 v2」并发布 v1（created_by = 当前用户）" data-done-msg="Agent 已创建（演示）">${icon('check')} 创建 Agent</button>
            <a class="btn btn--ghost" href="agents.html">取消</a>
          </div>
        </div>
      </div>
    </div>
  `;

  mountLayout({ crumb: ['Agent 资源', 'Agent 管理', '创建'], title: '创建 Agent', active: 'agents.html', content });
})();
