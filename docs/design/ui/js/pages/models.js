/* 模型管理 — 模型列表 / 供应商管理 双标签 */
(function () {
  const m = MOCK;
  const sym = (x) => (x.currency === 'CNY' ? '¥' : '$');

  const modelRows = m.models
    .map(
      (x) => `
      <tr>
        <td class="cell-main">${x.name}${x.isDefault ? `<span class="badge badge--primary" style="margin-left:8px">默认模型</span>` : ''}</td>
        <td>${x.provider}</td>
        <td class="mono">${x.ctx.toLocaleString()}</td>
        <td>${x.cap}</td>
        <td class="mono">${sym(x)}${x.in} / ${sym(x)}${x.out}<small class="muted"> /1K ${x.currency}</small></td>
        <td>${badge('model', x.status)}</td>
        <td>${x.owner}</td>
        <td class="nowrap">
          <button class="btn btn--ghost btn--sm" data-action="confirm" data-msg="模型测试 /models/:id/test 为前端占位路由（未挂后端）；唯一真实 test 端点是 /providers/:id/test" data-done-msg="模型测试（演示占位）">${icon('zap')} 测试</button>
          <button class="btn btn--ghost btn--sm" data-action="confirm" data-msg="编辑模型 ${x.name}（model:edit + 归属）" data-done-msg="编辑模型（演示）">${icon('pen')}</button>
          <button class="btn btn--ghost btn--sm" data-action="confirm" data-danger="1" data-msg="删除模型将同步解绑引用它的 Agent，确认删除？" data-done-msg="模型已删除（演示）">${icon('trash')}</button>
        </td>
      </tr>`
    )
    .join('');

  const providerRows = m.providers
    .map(
      (x) => `
      <tr>
        <td class="cell-main">${x.name}</td>
        <td class="mono">${x.type}</td>
        <td>${x.models}</td>
        <td>${badge('provider', x.status)}</td>
        <td>${x.owner}</td>
        <td>${x.updatedAt}</td>
        <td class="nowrap">
          <button class="btn btn--soft btn--sm" data-action="confirm" data-msg="对供应商 ${x.name} 执行连接测试（POST /providers/:id/test，映射 model:edit）" data-done-msg="连接测试完成（演示）">${icon('activity')} 连接测试</button>
          <button class="btn btn--ghost btn--sm" data-action="confirm" data-danger="1" data-msg="删除供应商将级联停用其下模型，确认删除？" data-done-msg="供应商已删除（演示）">${icon('trash')}</button>
        </td>
      </tr>`
    )
    .join('');

  const content = `
    ${pageHead('模型管理', 'LLM 模型与供应商接入、连接测试、用量与价格配置。providers 为公共资源，models 受对象归属约束。',
      `<button class="btn btn--primary" data-action="confirm" data-msg="添加模型：名称 / 模型标识 / 供应商 / 上下文长度 / 能力标签 / 价格（USD）/ 默认开关（model:create）" data-done-msg="添加模型（演示）">${icon('plus')} 添加模型</button>`)}

    <div class="card">
      <div class="tabs">
        <button class="tab active" data-action="tab" data-tab="models">${icon('cpu')} 模型列表</button>
        <button class="tab" data-action="tab" data-tab="providers">${icon('database')} 供应商管理</button>
      </div>

      <div data-tab-panel="models">
        <div class="toolbar">
          <input class="input" type="search" placeholder="搜索模型名称 / 标识">
          <select class="input"><option>全部供应商</option><option>OpenAI</option><option>阿里云百炼</option><option>Anthropic</option><option>DeepSeek</option><option>本地 vLLM</option></select>
          <select class="input"><option>全部状态</option><option>可用</option><option>已停用</option></select>
          <span class="spacer"></span><span class="muted small">共 ${m.models.length} 个模型</span>
        </div>
        <div class="table-wrap">
          <table class="data">
            <thead><tr>
              <th>模型名称</th><th>供应商</th><th>上下文</th><th>能力</th><th>价格（输入/输出）</th><th>状态</th><th>创建者</th><th>操作</th>
            </tr></thead>
            <tbody>${modelRows}</tbody>
          </table>
        </div>
        ${pagerHtml(m.models.length, 1, 10)}
      </div>

      <div data-tab-panel="providers" style="display:none">
        <div class="toolbar">
          <input class="input" type="search" placeholder="搜索供应商">
          <select class="input"><option>全部类型</option><option>openai</option><option>anthropic</option><option>aliyun</option><option>azure</option><option>local</option><option>custom</option></select>
          <span class="spacer"></span>
          <button class="btn btn--primary btn--sm" data-action="confirm" data-msg="新增供应商弹窗（名称 / 类型 / API Key / 端点，model:create）" data-done-msg="供应商已创建（演示）">${icon('plus')} 新增供应商</button>
        </div>
        <div class="table-wrap">
          <table class="data">
            <thead><tr>
              <th>供应商名称</th><th>类型</th><th>模型数</th><th>连接状态</th><th>归属</th><th>最近更新</th><th>操作</th>
            </tr></thead>
            <tbody>${providerRows}</tbody>
          </table>
        </div>
        ${pagerHtml(m.providers.length, 1, 10)}
        <p class="small muted" style="margin-top:10px">注：model_providers 不记录 created_by（公共资源）；连接测试是唯一 test 端点 /providers/:id/test。</p>
      </div>
    </div>

    <div class="card">
      <div class="card__title">添加模型（表单参考）</div>
      <div class="card__desc">原型展示创建表单字段，交互与真实表单一致；提交需 model:create 权限码。</div>
      <div class="form-grid">
        <div class="field col-4"><label>模型名称</label><input class="input" value="gpt-5-mini"></div>
        <div class="field col-4"><label>模型标识</label><input class="input is-mono" value="openai/gpt-5-mini"></div>
        <div class="field col-4"><label>供应商</label><select class="input"><option>OpenAI</option><option>Anthropic</option><option>DeepSeek</option></select></div>
        <div class="field col-4"><label>上下文长度</label><input class="input" value="160000"></div>
        <div class="field col-4"><label>能力标签</label><input class="input" value="对话 / 推理 / 工具调用"></div>
        <div class="field col-4"><label>价格 输入 / 输出（USD/1K）</label>
          <div class="row"><input class="input" style="width:90px" value="0.80"><input class="input" style="width:90px" value="2.40"></div>
        </div>
        <div class="field col-6"><label>描述</label><input class="input" value="轻量高性价比，默认用于批量任务"></div>
        <div class="col-6" style="display:flex;align-items:flex-end">
          <label class="check-row"><input type="checkbox">设为平台默认模型</label>
        </div>
      </div>
      <div class="form-actions">
        <button class="btn btn--primary" data-action="confirm" data-msg="保存新模型（created_by 记为当前用户）" data-done-msg="模型已创建（演示）">${icon('check')} 保存</button>
        <button class="btn btn--ghost">取消</button>
      </div>
    </div>
  `;

  mountLayout({ crumb: ['Agent 资源', '模型管理'], title: '模型管理', active: 'models.html', content });
})();
