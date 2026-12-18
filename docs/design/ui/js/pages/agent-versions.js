/* Agent 版本管理 — 版本列表 + 发布 + 回滚 */
(function () {
  const a = MOCK.agents[0];
  const rows = MOCK.agentVersions.map((x) => `
  <tr>
    <td class="cell-main mono">${x.version}</td>
    <td>${x.note}</td>
    <td>${x.publisher}</td>
    <td>${x.time}</td>
    <td class="nowrap">
      ${x.current ? '<span class="badge badge--primary">当前</span>' :
        `<button class="btn btn--soft btn--sm" data-action="confirm" data-danger="1" data-msg="回滚到 ${x.version}？回滚将基于该版本创建新版本记录（入参 version_id）" data-done-msg="已回滚（演示）">回滚</button>`}
    </td>
  </tr>`).join('');

  const content = `
    ${pageHead('版本管理 · ' + a.name, '版本列表 + 发布 + 回滚。发布 / 回滚需 agent:publish 权限码且仅 owner 或超管可操作。',
      `<a class="btn btn--ghost" href="agent-detail.html">${icon('chevron-left')} 详情</a>
       <button class="btn btn--primary" data-action="confirm" data-msg="发布当前草稿为 ${MOCK.agentVersions[0].version}？发布后即时生效" data-done-msg="新版本已发布（演示）">${icon('zap')} 发布新版本</button>`)}

    <div class="card">
      <div class="table-wrap">
        <table class="data">
          <thead><tr><th style="width:70px">版本</th><th>变更说明</th><th>发布人</th><th>发布时间</th><th>操作</th></tr></thead>
          <tbody>${rows}</tbody>
        </table>
      </div>
      <p class="small muted" style="margin-top:10px">回滚入参为 version_id（版本记录 ID）；45004 表示版本不存在。</p>
    </div>
  `;
  mountLayout({ crumb: ['Agent 资源', 'Agent 管理', a.name, '版本'], title: '版本管理', active: 'agents.html', content });
})();
