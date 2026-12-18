/* 知识库管理 — 列表 / 文档 / 分段 / 检索测试（标签页） */
(function () {
  const m = MOCK;

  const kbRows = m.knowledge.map((k) => `
  <tr>
    <td class="cell-main"><b>${k.name}</b></td>
    <td>${badge('kb', k.status)}</td>
    <td class="mono">${k.docs}</td>
    <td class="mono">${k.segments.toLocaleString()}</td>
    <td class="mono">${k.hits.toLocaleString()}</td>
    <td class="mono">${k.model}</td>
    <td>${k.owner}</td>
    <td class="nowrap">
      <button class="btn btn--soft btn--sm" data-action="confirm" data-msg="进入「${k.name}」文档管理（knowledge:list）" data-done-msg="已进入文档管理（演示）">${icon('folder')} 文档</button>
      <button class="btn btn--ghost btn--sm" data-action="confirm" data-msg="检索测试（knowledge:test + 归属）" data-done-msg="检索测试（演示）">${icon('search')}</button>
      <button class="btn btn--ghost btn--sm" data-action="confirm" data-danger="1" data-msg="删除知识库将同时删除其文档与分段（knowledge:delete），确认？" data-done-msg="知识库已删除（演示）">${icon('trash')}</button>
    </td>
  </tr>`).join('');

  const docRows = m.knowledgeDocs.map((d) => `
  <tr>
    <td class="cell-main mono" style="font-size:12.5px">${d.name}</td>
    <td class="mono">${d.type}</td>
    <td>${d.size}</td>
    <td>${badge('kbdoc', d.status)}${d.status === 'failed' ? '<div class="small muted">43011 仅失败可重试</div>' : ''}</td>
    <td class="mono">${d.segments || '—'}</td>
    <td class="mono">${d.wordCount ? d.wordCount.toLocaleString() : '—'}</td>
    <td>${d.uploaded}</td>
    <td class="nowrap">
      ${d.status === 'failed' ? '<button class="btn btn--soft btn--sm" data-action="confirm" data-msg="重试解析「旧版政策.txt」（knowledge:edit）" data-done-msg="已重新提交解析（演示）">重试</button>' : `<button class="btn btn--ghost btn--sm" data-action="confirm" data-msg="查看分段列表" data-done-msg="分段列表（演示）">分段</button>`}
      <button class="btn btn--ghost btn--sm" data-action="confirm" data-danger="1" data-msg="删除文档（knowledge:delete + 归属）" data-done-msg="文档已删除（演示）">${icon('trash')}</button>
    </td>
  </tr>`).join('');

  const segRows = [1, 2, 3, 4].map((i) => `
  <tr>
    <td class="mono">#${i}</td>
    <td style="max-width:340px">${
      i === 1 ? '用户询问订单状态时，客服应先调用订单查询工具，根据返回的物流节点给出预计送达时间；若 48 小时无更新，引导用户回复"申请工单"。'
      : i === 2 ? '退款政策（2026Q4）：签收 7 天内无理由退款，15 天内质量问题退款；退款原路返回，预计 1-3 个工作日到账。'
      : i === 3 ? '会员用户改地址规则：发货前可免费修改一次，发货后需联系客服并承担改派费用。'
      : '发票开具：订单完成后 72 小时内可开具电子发票，抬头错误可在 30 天内申请重开。'}</td>
    <td class="mono">512</td>
    <td class="mono">84</td>
    <td class="mono">${38 - i * 3}</td>
    <td class="nowrap">
      <button class="btn btn--ghost btn--sm" data-action="confirm" data-msg="编辑分段 #${i}（knowledge:edit）" data-done-msg="分段已更新（演示）">${icon('pen')} 编辑</button>
      <button class="btn btn--ghost btn--sm" data-action="confirm" data-danger="1" data-msg="删除分段 #${i}（knowledge:delete）" data-done-msg="分段已删除（演示）">${icon('trash')}</button>
    </td>
  </tr>`).join('');

  const hits = [
    { s: '用户询问订单状态时，客服应先调用订单查询工具…', doc: 'FAQ_常见问题.pdf', sim: 0.91 },
    { s: '退款政策（2026Q4）：签收 7 天内无理由退款…', doc: '退款政策_2026Q4.pdf', sim: 0.84 },
    { s: '会员用户改地址规则：发货前可免费修改一次…', doc: '客服话术手册.docx', sim: 0.72 },
  ].map((h, i) => `
  <div class="card mb-0" style="padding:14px">
    <div class="row spread"><b class="small" style="color:var(--primary-600)">Top ${i + 1} · 相似度 ${h.sim}</b><span class="badge badge--plain">${h.doc}</span></div>
    <p class="small muted" style="margin-top:6px">${h.s}</p>
  </div>`).join('');

  const content = `
    ${pageHead('知识库管理', 'RAG 知识库：文档上传、自动分段、检索测试。存储于 MinIO，索引状态实时更新。',
      `<button class="btn btn--primary" data-action="confirm" data-msg="创建知识库（knowledge:create）：名称 / 描述 / 嵌入模型 / 分段方式 / 检索策略" data-done-msg="创建知识库（演示）">${icon('plus')} 创建知识库</button>`)}

    <div class="card">
      <div class="tabs">
        <button class="tab active" data-action="tab" data-tab="list">知识库列表</button>
        <button class="tab" data-action="tab" data-tab="docs">文档管理 · 客服知识库</button>
        <button class="tab" data-action="tab" data-tab="segs">分段管理</button>
        <button class="tab" data-action="tab" data-tab="test">检索测试</button>
      </div>

      <div data-tab-panel="list">
        <div class="toolbar">
          <input class="input" type="search" placeholder="搜索知识库名称">
          <select class="input"><option>全部状态</option><option>就绪</option><option>索引中</option><option>索引异常</option><option>空库</option></select>
          <span class="spacer"></span><span class="muted small">共 ${m.knowledge.length} 个知识库</span>
        </div>
        <div class="table-wrap">
          <table class="data">
            <thead><tr><th>名称</th><th>状态</th><th>文档数</th><th>分段数</th><th>命中次数</th><th>嵌入模型</th><th>创建者</th><th>操作</th></tr></thead>
            <tbody>${kbRows}</tbody>
          </table>
        </div>
      </div>

      <div data-tab-panel="docs" style="display:none">
        <div class="toolbar">
          <input class="input" type="search" placeholder="搜索文件名">
          <select class="input"><option>全部状态</option><option>已完成</option><option>处理中</option><option>失败</option></select>
          <span class="spacer"></span>
          <button class="btn btn--primary btn--sm" data-action="confirm" data-msg="上传文档（pdf / docx / txt / md，单个 ≤ 20MB，knowledge:edit）" data-done-msg="文档已上传并开始解析（演示）">${icon('upload')} 上传文档</button>
        </div>
        <div class="table-wrap">
          <table class="data">
            <thead><tr><th>文件名</th><th>类型</th><th>大小</th><th>状态</th><th>分段数</th><th>字数</th><th>上传时间</th><th>操作</th></tr></thead>
            <tbody>${docRows}</tbody>
          </table>
        </div>
      </div>

      <div data-tab-panel="segs" style="display:none">
        <div class="table-wrap">
          <table class="data">
            <thead><tr><th style="width:56px">序号</th><th>内容摘要</th><th>字数</th><th>Token</th><th>命中次数</th><th>操作</th></tr></thead>
            <tbody>${segRows}</tbody>
          </table>
        </div>
      </div>

      <div data-tab-panel="test" style="display:none">
        <div class="row wrap" style="gap:10px">
          <input class="input" style="flex:1;min-width:240px" value="退款多久到账">
          <select class="input" style="width:130px"><option>TopK 3</option><option>TopK 5</option></select>
          <button class="btn btn--primary">${icon('search')} 检索</button>
        </div>
        <p class="small muted" style="margin:10px 0 14px">检索测试走 /retrieval-test（knowledge:test + 归属）；以下为模拟召回结果。</p>
        <div class="stack">${hits}</div>
      </div>
    </div>
  `;
  mountLayout({ crumb: ['Agent 资源', '知识库管理'], title: '知识库管理', active: 'knowledge.html', content });
})();
