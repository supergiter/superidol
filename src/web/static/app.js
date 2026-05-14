/**
 * Radar 前端交互逻辑
 */

(function () {
  'use strict';

  // ============ 深色模式 ============
  const THEME_KEY = 'radar-theme';

  function getTheme() {
    return localStorage.getItem(THEME_KEY) || 'light';
  }

  function setTheme(theme) {
    document.body.setAttribute('data-theme', theme);
    localStorage.setItem(THEME_KEY, theme);
    updateThemeButton(theme);
  }

  function toggleTheme() {
    const current = getTheme();
    const next = current === 'light' ? 'dark' : 'light';
    setTheme(next);
  }

  function updateThemeButton(theme) {
    const btn = document.getElementById('theme-toggle');
    if (!btn) return;
    const span = btn.querySelector('span');
    if (span) {
      span.textContent = theme === 'light' ? '\u25d0' : '\u25d1';
    }
    const text = btn.childNodes[2] || btn.lastChild;
    if (text && text.nodeType === Node.TEXT_NODE) {
      text.textContent = theme === 'light' ? ' 深色模式' : ' 浅色模式';
    }
  }

  function initTheme() {
    setTheme(getTheme());
  }

  // ============ 汇总卡片折叠/展开 ============
  function getCollapseKey(subId) {
    return 'radar-digest-collapsed-' + subId;
  }

  function isCollapsed(subId) {
    return localStorage.getItem(getCollapseKey(subId)) === 'true';
  }

  function setCollapsed(subId, collapsed) {
    localStorage.setItem(getCollapseKey(subId), String(collapsed));
  }

  function initDigestToggle() {
    const toggleBtn = document.querySelector('.digest-toggle');
    if (!toggleBtn) return;

    const card = toggleBtn.closest('.digest-card');
    if (!card) return;

    const subId = card.getAttribute('data-sub-id');
    const body = card.querySelector('.digest-body');
    const textSpan = toggleBtn.querySelector('.toggle-text');
    const iconSpan = toggleBtn.querySelector('.toggle-icon');

    if (!subId || !body) return;

    // 初始化折叠状态
    const collapsed = isCollapsed(subId);
    if (collapsed) {
      body.classList.add('collapsed');
      if (textSpan) textSpan.textContent = '展开';
      if (iconSpan) iconSpan.innerHTML = '&#x25bc;';
    }

    toggleBtn.addEventListener('click', function () {
      const nowCollapsed = body.classList.toggle('collapsed');
      setCollapsed(subId, nowCollapsed);
      if (textSpan) textSpan.textContent = nowCollapsed ? '展开' : '收起';
      if (iconSpan) iconSpan.innerHTML = nowCollapsed ? '&#x25bc;' : '&#x25b2;';
    });
  }

  // ============ 事件绑定 ============
  function bindEvents() {
    const themeBtn = document.getElementById('theme-toggle');
    if (themeBtn) {
      themeBtn.addEventListener('click', toggleTheme);
    }
  }

  // ============ 入口 ============
  function init() {
    initTheme();
    bindEvents();
    initDigestToggle();
    console.log('Radar UI initialized. Theme:', getTheme());
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
