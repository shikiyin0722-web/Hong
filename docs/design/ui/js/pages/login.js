/* 登录页 — 验证码刷新 + 演示提交 */
(function () {
  function randomCaptcha(el) {
    const chars = 'ABCDEFGHJKMNPQRSTUVWXYZ23456789';
    let code = '';
    for (let i = 0; i < 4; i++) code += chars[Math.floor(Math.random() * chars.length)];
    el.textContent = code;
    el.dataset.key = 'uuid-' + Math.random().toString(16).slice(2, 10);
  }

  const box = document.getElementById('captchaBox');
  box.addEventListener('click', () => {
    randomCaptcha(box);
    document.getElementById('captchaCode').value = '';
  });

  document.getElementById('loginForm').addEventListener('submit', (e) => {
    e.preventDefault();
    const btn = document.getElementById('loginBtn');
    const err = document.getElementById('loginError');
    const code = document.getElementById('captchaCode').value.trim().toUpperCase();

    /* 演示校验：先验证码、后用户名密码（固化规格 §5.1 校验顺序） */
    if (code !== box.textContent.trim()) {
      err.innerHTML = icon('warning') + '<span>验证码错误（10002），该验证码已作废，请刷新后重试</span>';
      err.classList.add('show');
      randomCaptcha(box);
      return;
    }
    const u = document.getElementById('username').value.trim();
    const p = document.getElementById('password').value;
    if (!u || !p) {
      err.innerHTML = icon('warning') + '<span>请输入用户名和密码</span>';
      err.classList.add('show');
      return;
    }
    if (u !== 'admin' || p !== '123456') {
      err.innerHTML = icon('warning') + '<span>用户名或密码错误（10005）</span>';
      err.classList.add('show');
      randomCaptcha(box);
      return;
    }
    err.classList.remove('show');
    btn.disabled = true;
    btn.textContent = '登录中…';
    setTimeout(() => {
      location.href = 'index.html';
    }, 600);
  });

  randomCaptcha(box);
})();
