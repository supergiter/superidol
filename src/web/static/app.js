/** 
 * Radar 前端交互逻辑
 */

(function () {
  'use strict';

  // ============ DOM 引用 ============
  var overlay = null;
  var modalCloseBtn = null;
  var modalCancelBtn = null;
  var keywordInput = null;
  var keywordCount = null;
  var descInput = null;
  var descCount = null;
  var createBtn = null;
  var toastContainer = null;

  function cacheDom() {
    overlay = document.getElementById('modal-overlay');
    modalCloseBtn = document.getElementById('modal-close');
    modalCancelBtn = document.getElementById('modal-cancel');
    keywordInput = document.getElementById('modal-keyword');
    keywordCount = document.getElementById('modal-keyword-count');
    descInput = document.getElementById('modal-desc');
    descCount = document.getElementById('modal-desc-count');
    createBtn = document.getElementById('modal-create');
    toastContainer = document.getElementById('toast-container');
  }

  // ============ 字符计数 ============
  function updateCounts() {
    if (keywordInput && keywordCount) {
      var len = keywordInput.value.length;
      keywordCount.textContent = len + ' / 30';
    }
    if (descInput && descCount) {
      var len2 = descInput.value.length;
      descCount.textContent = len2 + ' / 200';
    }
    updateCreateButton();
  }

  function updateCreateButton() {
    if (!createBtn) return;
    var kw = keywordInput ? keywordInput.value.trim() : '';
    createBtn.disabled = !kw;
  }

  // ============ 模态框开关 ============
  function openModal() {
    if (!overlay) return;
    if (keywordInput) { keywordInput.value = ''; keywordInput.focus(); }
    if (descInput) { descInput.value = ''; }
    updateCounts();
    overlay.style.display = 'flex';
  }

  function closeModal() {
    if (!overlay) return;
    overlay.style.display = 'none';
  }

  // ============ Toast ============
  function showToast(msg, isError) {
    if (!toastContainer) return;
    var el = document.createElement('div');
    el.className = 'toast' + (isError ? ' toast-error' : '');
    el.textContent = msg;
    toastContainer.appendChild(el);
    requestAnimationFrame(function () {
      el.classList.add('toast-show');
    });
    setTimeout(function () {
      el.classList.add('toast-hide');
      setTimeout(function () {
        if (el.parentNode) el.parentNode.removeChild(el);
      }, 200);
    }, 3000);
  }

  // ============ 创建订阅 ============
  function createSubscription() {
    if (!createBtn || !keywordInput) return;
    var keyword = keywordInput.value.trim();
    var desc = descInput ? descInput.value.trim() : '';
    if (!keyword) { showToast('关键词不能为空', true); return; }
    if (keyword.length > 30) { showToast('关键词最长 30 个字符', true); return; }
    if (desc.length > 200) { showToast('描述最长 200 个字符', true); return; }

    var xhr = new XMLHttpRequest();
    xhr.open('POST', '/api/subscriptions');
    xhr.setRequestHeader('Content-Type', 'application/json');
    xhr.onload = function () {
      if (xhr.status === 201) {
        var resp = JSON.parse(xhr.responseText);
        closeModal();
        showToast('订阅创建成功', false);
        setTimeout(function () { window.location.href = '/sub/' + resp.sub_id; }, 500);
      } else {
        try {
          var err = JSON.parse(xhr.responseText);
          showToast(err.error || '创建失败', true);
        } catch (e) { showToast('创建失败', true); }
      }
    };
    xhr.onerror = function () { showToast('网络错误', true); };
    xhr.send(JSON.stringify({ keyword: keyword, description: desc }));
  }

  // ============ 深色模式 ============
  var THEME_KEY = 'radar-theme';
  function getTheme() { return localStorage.getItem(THEME_KEY) || 'light'; }
  function setTheme(theme) {
    document.body.setAttribute('data-theme', theme);
    localStorage.setItem(THEME_KEY, theme);
    updateThemeButton(theme);
  }
  function toggleTheme() {
    var current = getTheme();
    setTheme(current === 'light' ? 'dark' : 'light');
  }
  function updateThemeButton(theme) {
    var btn = document.getElementById('theme-toggle');
    if (!btn) return;
    var span = btn.querySelector('span');
    if (span) span.textContent = theme === 'light' ? '\u25d0' : '\u25d1';
    var text = btn.childNodes[2] || btn.lastChild;
    if (text && text.nodeType === Node.TEXT_NODE) {
      text.textContent = theme === 'light' ? ' 深色模式' : ' 浅色模式';
    }
  }
  function initTheme() { setTheme(getTheme()); }

  // ============ 折叠/展开 ============
  function getCollapseKey(sid) { return 'radar-digest-collapsed-' + sid; }
  function isCollapsed(sid) { return localStorage.getItem(getCollapseKey(sid)) === 'true'; }
  function setCollapsed(sid, v) { localStorage.setItem(getCollapseKey(sid), String(v)); }
  function initDigestToggle() {
    var btn = document.querySelector('.digest-toggle');
    if (!btn) return;
    var card = btn.closest('.digest-card');
    if (!card) return;
    var subId = card.getAttribute('data-sub-id');
    var body = card.querySelector('.digest-body');
    var tSpan = btn.querySelector('.toggle-text');
    var iSpan = btn.querySelector('.toggle-icon');
    if (!subId || !body) return;
    if (isCollapsed(subId)) {
      body.classList.add('collapsed');
      if (tSpan) tSpan.textContent = '展开';
      if (iSpan) iSpan.innerHTML = '&#x25bc;';
    }
    btn.addEventListener('click', function () {
      var c = body.classList.toggle('collapsed');
      setCollapsed(subId, c);
      if (tSpan) tSpan.textContent = c ? '展开' : '收起';
      if (iSpan) iSpan.innerHTML = c ? '&#x25bc;' : '&#x25b2;';
    });
  }

  function initEventCardToggle() {
   var cards = document.querySelectorAll('.event-card');
   if (!cards.length) return;
   cards.forEach(function (card) {
     card.addEventListener('click', function () {
       var expand = card.querySelector('.event-expand');
       var indicator = card.querySelector('.event-toggle-indicator');
       if (!expand || !indicator) return;
       var isHidden = expand.hasAttribute('hidden');
       if (isHidden) {
         expand.removeAttribute('hidden');
         indicator.innerHTML = '&#x25be;';
       } else {
         expand.setAttribute('hidden', '');
         indicator.innerHTML = '&#x25b8;';
       }
     });
   });
 }

 // ============ 事件绑定 ============
  function bindEvents() {
    var themeBtn = document.getElementById('theme-toggle');
    if (themeBtn) themeBtn.addEventListener('click', toggleTheme);
    var btnNewSub = document.querySelector('.btn-new-sub');
    if (btnNewSub) btnNewSub.addEventListener('click', openModal);
    if (modalCloseBtn) modalCloseBtn.addEventListener('click', closeModal);
    if (modalCancelBtn) modalCancelBtn.addEventListener('click', closeModal);
    if (overlay) {
      overlay.addEventListener('click', function (e) {
        if (e.target === overlay) closeModal();
      });
    }
    if (keywordInput) keywordInput.addEventListener('input', updateCounts);
    if (descInput) descInput.addEventListener('input', updateCounts);
    if (createBtn) createBtn.addEventListener('click', createSubscription);
  }

  // ============ 入口 ============
  function init() {
    cacheDom();
    initTheme();
    bindEvents();
    initDigestToggle();
    initEventCardToggle();
    updateCreateButton();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
