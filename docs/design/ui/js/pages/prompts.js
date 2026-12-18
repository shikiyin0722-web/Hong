/* Prompt 管理 — 列表 + 表单参考 */
(function () {
  const m = MOCK;

  const rows = m.prompts.map((p) => `
  <tr>
    <td class="cell-main"><b>${p.name}</b>
      <div class="small muted">${p.tags.map((t) => '#' + t).join(' ')}</div></td>
    <td>${p.category}</td>
    <td class="mono">${p.version}</td>
    <td>${badge('prompt', p.status)}</td>
    <td>${p.owner}</td>
    <td>${p.updatedAt}</td>
    <td class="nowrap">
      <button class="btn btn--soft btn--sm" data-action="confirm" data-msg="发布该 Prompt 新版本（prompt:publish + 归属）" data-done-msg="已发布（演示）">发布</button>
      <button class="btn btn--ghost btn--sm" data-action="confirm" data-msg="编辑 Prompt（prompt:edit）" data-done-msg="编辑（演示）">${icon('pen')}</button>
      <button class="btn btn--ghost btn--sm" data-action="confirm" data-danger="1" data-msg="删除 Prompt 将同时删除其版本历史（prompt:delete），确认？" data-done-msg="Prompt 已删除（演示）">${icon('trash')}</button>
    </td>
  </tr>`).join('');

  const content = `
    ${pageHead('Prompt 管理', '提示词模板的版本化编排；发布需 prompt:publish，非 owner 写操作返回 40302。',
      `<a class="btn btn--primary" href="#promptForm">${icon('plus')} 创建 Prompt</a>`)}

    <div class="card">
      <div class="toolbar">
        <input class="input" type="search" placeholder="搜索 Prompt 名称 / 标签">
        <select class="input"><option>全部分类</option><option>对话引导</option><option>数据分析</option><option>专业文档</option><option>系统级</option></select>
        <select class="input"><option>全部状态</option><option>已发布</option><option>草稿</option></select>
        <span class="spacer"></span><span class="muted small">共 ${m.prompts.length} 条</span>
      </div>
      <div class="table-wrap">
        <table class="data">
          <thead><tr><th>名称 / 标签</th><th>分类</th><th>版本</th><th>状态</th><th>创建者</th><th>更新</th><th>操作</th></tr></thead>
          <tbody>${rows}</tbody>
        </table>
      </div>
      ${pagerHtml(m.prompts.length, 1, 10)}
      <p class="small muted" style="margin-top:10px">版本历史与回滚见 prompt-plan「/prompts/:id/versions」契约；回滚入参统一 version_id。</p>
    </div>

    <div class="card" id="promptForm">
      <div class="card__title">新建 Prompt（表单参考）</div>
      <div class="card__desc">正文支持 {{变量}} 占位；保存为草稿，发布后进入版本线。</div>
      <div class="form-grid">
        <div class="field col-4"><label>名称 <span style="color:var(--amber)">*</span></label><input class="input" value="周报摘要生成"></div>
        <div class="field col-4"><label>分类</label><select class="input"><option>数据分析</option></select></div>
        <div class="field col-4"><label>标签</label><input class="input" value="周报, 摘要, 运营"></div>
        <div class="field col-12"><label>正文 <span style="color:var(--amber)">*</span></label>
          <textarea class="input" style="min-height:130px;font-family:var(--font-mono);font-size:12.5px">请将以下本周数据源 {{data_source}} 汇总为周报：1) 关键指标环比；2) 异常波动与归因；3) 下周风险与动作建议。输出 Markdown，不超过 400 字。</textarea>
        </div>
      </div>
      <div class="form-actions">
        <button class="btn btn--primary" data-action="confirm" data-msg="保存 Prompt 草稿" data-done-msg="Prompt 草稿已保存（演示）">${icon('check')} 保存草稿</button>
        <button class="btn btn--ghost" data-action="confirm" data-msg="保存并立即发布 v1（prompt:publish）" data-done-msg="已发布（演示）">保存并发布</button>
      </div>
    </div>
  `;
  mountLayout({ crumb: ['Agent 资源', 'Prompt 管理'], title: 'Prompt 管理', active: 'prompts.html', content });
})();
