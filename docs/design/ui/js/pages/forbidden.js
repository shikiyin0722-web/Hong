/* 403 无权限页（V3 §5.2.6：无权限进入路由时展示） */
(function () {
  const content = `
    <div class="forbidden">
      <div class="forbidden__code">403</div>
      <h2>没有权限访问该页面</h2>
      <p>当前账号缺少所需权限码（40301），或非资源创建者（40302）。可前往「系统管理 → 角色」检查角色权限，或联系管理员为你分配。</p>
      <div class="row" style="margin-top:10px">
        <a class="btn btn--primary" href="index.html">${icon('dashboard')} 返回工作台</a>
        <a class="btn btn--ghost" href="system.html">${icon('shield')} 查看系统管理</a>
      </div>
    </div>
  `;
  mountLayout({ crumb: ['系统', '无权限'], title: '无权限', active: '', content, assistant: false });
})();
