(function () {
  'use strict';

  function getCookie(name) {
    const match = document.cookie.match(new RegExp('(^|;\\s*)(' + name + ')=([^;]*)'));
    return match ? decodeURIComponent(match[3]) : null;
  }

  function showToast(message, type) {
    let container = document.getElementById('pe-toast-container');
    if (!container) {
      container = document.createElement('div');
      container.id = 'pe-toast-container';
      container.className = 'toast-container position-fixed bottom-0 end-0 p-3';
      container.style.zIndex = '1100';
      document.body.appendChild(container);
    }
    const bgClass = type === 'error' ? 'bg-danger' : type === 'warning' ? 'bg-warning text-dark' : 'bg-info text-dark';
    const el = document.createElement('div');
    el.className = `toast align-items-center ${bgClass} border-0 show mb-2`;
    el.setAttribute('role', 'alert');
    el.innerHTML = `<div class="d-flex"><div class="toast-body fw-semibold">${escapeHtml(message)}</div><button type="button" class="btn-close me-2 m-auto" data-bs-dismiss="toast"></button></div>`;
    container.appendChild(el);
    setTimeout(() => { el.remove(); }, 3400);
  }

  function escapeHtml(str) {
    const div = document.createElement('div');
    div.textContent = str == null ? '' : String(str);
    return div.innerHTML;
  }

  // Live search suggestions
  const searchInput = document.getElementById('pe-live-search');
  const suggestionsBox = document.getElementById('pe-search-suggestions');
  let searchTimer = null;

  if (searchInput && suggestionsBox) {
    searchInput.addEventListener('input', function () {
      const q = this.value.trim();
      clearTimeout(searchTimer);
      if (q.length < 2) {
        suggestionsBox.classList.remove('show');
        suggestionsBox.innerHTML = '';
        return;
      }
      searchTimer = setTimeout(() => {
        fetch(`/search/suggestions/?q=${encodeURIComponent(q)}`, {
          headers: { 'X-Requested-With': 'XMLHttpRequest' },
        })
          .then(r => r.json())
          .then(data => {
            if (!data.results || data.results.length === 0) {
              suggestionsBox.innerHTML = `<div class="p-3 small text-secondary">No products found for "<strong>${escapeHtml(q)}</strong>". Try searching Arduino, ESP32, sensor, resistor, or SKU.</div>`;
              suggestionsBox.classList.add('show');
              return;
            }
            suggestionsBox.innerHTML = data.results.map(item => `
              <a href="${escapeHtml(item.url)}" class="pe-suggestion-item">
                ${item.image ? `<img src="${escapeHtml(item.image)}" class="pe-suggestion-thumb" alt="">` : '<div class="pe-suggestion-thumb d-grid place-items-center"><i class="bi bi-cpu"></i></div>'}
                <div class="flex-grow-1 overflow-hidden">
                  <div class="text-truncate fw-semibold small">${escapeHtml(item.name)}</div>
                  <div class="small text-secondary">${escapeHtml(item.category)} • SKU: ${escapeHtml(item.sku)} ${item.is_demo ? '<span class="text-warning">[DEMO]</span>' : ''}</div>
                </div>
                <div class="text-end">
                  <div class="fw-bold text-info small">₹${escapeHtml(item.price)}</div>
                  <div class="small ${item.in_stock ? 'text-success' : 'text-danger'}" style="font-size:.7rem;">${item.in_stock ? 'In stock' : 'Out of stock'}</div>
                </div>
              </a>
            `).join('') + `<a href="/products/?q=${encodeURIComponent(q)}" class="d-block text-center py-2 small fw-semibold text-info border-top border-secondary border-opacity-25">View all results for "${escapeHtml(q)}" →</a>`;
            suggestionsBox.classList.add('show');
          })
          .catch(() => {});
      }, 220);
    });

    document.addEventListener('click', (e) => {
      if (!searchInput.contains(e.target) && !suggestionsBox.contains(e.target)) {
        suggestionsBox.classList.remove('show');
      }
    });
  }

  // AJAX Add to Cart forms
  document.addEventListener('submit', function (e) {
    const form = e.target.closest('form.js-add-to-cart');
    if (!form) return;
    const submitter = e.submitter;
    if (submitter && submitter.name === 'buy_now') return; // Normal redirect to checkout
    e.preventDefault();
    const formData = new FormData(form);
    fetch(form.action, {
      method: 'POST',
      body: formData,
      headers: {
        'X-Requested-With': 'XMLHttpRequest',
        'X-CSRFToken': getCookie('csrftoken') || '',
      },
    })
      .then(r => r.json().then(d => ({ ok: r.ok, data: d })))
      .then(({ ok, data }) => {
        if (typeof data.cart_count === 'number') {
          document.querySelectorAll('.js-cart-count').forEach(el => { el.textContent = data.cart_count; });
        }
        showToast(data.message || (ok ? 'Added to cart.' : 'Could not add item.'), ok ? 'success' : 'warning');
      })
      .catch(() => form.submit());
  });

  // AJAX Wishlist toggles
  document.addEventListener('click', function (e) {
    const btn = e.target.closest('.js-wish-toggle');
    if (!btn) return;
    e.preventDefault();
    const url = btn.dataset.url;
    fetch(url, {
      method: 'POST',
      headers: {
        'X-Requested-With': 'XMLHttpRequest',
        'X-CSRFToken': getCookie('csrftoken') || '',
      },
    })
      .then(r => {
        if (r.redirected && r.url.includes('/accounts/login/')) {
          window.location.href = r.url;
          return null;
        }
        return r.json();
      })
      .then(data => {
        if (!data) return;
        btn.classList.toggle('active', Boolean(data.added));
        const icon = btn.querySelector('i');
        if (icon) {
          icon.className = data.added ? 'bi bi-heart-fill' : 'bi bi-heart';
        }
        if (typeof data.wishlist_count === 'number') {
          document.querySelectorAll('.js-wishlist-count').forEach(el => { el.textContent = data.wishlist_count; });
        }
        showToast(data.message, 'success');
      })
      .catch(() => {});
  });

  // Product Image Zoom on hover
  const zoomBox = document.getElementById('pe-zoom-box');
  const zoomImg = document.getElementById('pe-zoom-img');
  if (zoomBox && zoomImg) {
    zoomBox.addEventListener('mousemove', function (e) {
      const rect = zoomBox.getBoundingClientRect();
      const x = ((e.clientX - rect.left) / rect.width) * 100;
      const y = ((e.clientY - rect.top) / rect.height) * 100;
      zoomImg.style.transformOrigin = `${x}% ${y}%`;
      zoomImg.style.transform = 'scale(1.85)';
    });
    zoomBox.addEventListener('mouseleave', function () {
      zoomImg.style.transformOrigin = 'center center';
      zoomImg.style.transform = 'scale(1)';
    });
  }

  // Thumbnail switcher
  document.querySelectorAll('.js-gallery-thumb').forEach(thumb => {
    thumb.addEventListener('click', function () {
      if (zoomImg && this.dataset.src) {
        zoomImg.src = this.dataset.src;
      }
      document.querySelectorAll('.js-gallery-thumb').forEach(t => t.classList.remove('border-info'));
      this.classList.add('border-info');
    });
  });

  // Quantity steppers
  document.addEventListener('click', function (e) {
    const btn = e.target.closest('.js-qty-btn');
    if (!btn) return;
    const input = document.getElementById(btn.dataset.target);
    if (!input) return;
    const max = parseInt(input.max || '999', 10);
    const min = parseInt(input.min || '1', 10);
    let val = parseInt(input.value || '1', 10) + parseInt(btn.dataset.step || '1', 10);
    val = Math.max(min, Math.min(max, val));
    input.value = val;
    if (btn.dataset.autoSubmit === '1' && input.form) {
      input.form.submit();
    }
  });

  // PWA Install App Prompt (Android Chrome / Desktop + iOS instructions)
  let deferredInstallPrompt = null;
  window.addEventListener('beforeinstallprompt', (e) => {
    e.preventDefault();
    deferredInstallPrompt = e;
    document.querySelectorAll('.js-pwa-install').forEach(btn => btn.classList.remove('d-none'));
  });
  document.addEventListener('click', function (e) {
    const btn = e.target.closest('.js-pwa-install');
    if (!btn) return;
    if (deferredInstallPrompt) {
      deferredInstallPrompt.prompt();
      deferredInstallPrompt.userChoice.then(() => { deferredInstallPrompt = null; });
    } else {
      const isIOS = /iPad|iPhone|iPod/.test(navigator.userAgent);
      showToast(
        isIOS
          ? 'On iPhone/iPad: tap Share (⬆️) → "Add to Home Screen" to install PIYUSH ELECTRONICS.'
          : 'In Chrome menu (⋮), tap "Add to Home screen" or "Install app" to install PIYUSH ELECTRONICS.',
        'info'
      );
    }
  });
})();
