// Relay Studio — Modular Workspace Shell & Command Center Hydration
import { apiRequest } from './core/api.js';
import { normalizeErrorMessage } from './core/errors.js';

export class RelayStudioShell {
  constructor() {
    this.initialized = false;
  }

  init() {
    if (this.initialized) return;
    this.initialized = true;
    this._initSidebarCollapse();
    this._bindNavigationObserver();
    this._initCommandPalette();
    this.refreshCommandCenter();
  }

  _initCommandPalette() {
    const backdrop = document.getElementById('modal-command-palette');
    const input = document.getElementById('cmd-palette-input');
    if (!backdrop || !input) return;

    document.addEventListener('keydown', (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        this.openCommandPalette();
      } else if (e.key === 'Escape') {
        this.closeCommandPalette();
        this.closeDrawer();
      }
    });

    backdrop.addEventListener('click', (e) => {
      if (e.target === backdrop) this.closeCommandPalette();
    });

    input.addEventListener('input', () => this._renderCommandItems(input.value));
  }

  _getCommands() {
    return [
      { label: 'Go to Command Center', kbd: 'G D', run: () => window.app?.navigate('dashboard') },
      { label: 'Go to Audience', kbd: 'G A', run: () => window.app?.navigate('contacts') },
      { label: 'Go to Message Studio', kbd: 'G M', run: () => window.app?.navigate('templates') },
      { label: 'Go to Asset Library', kbd: 'G L', run: () => window.app?.navigate('media') },
      { label: 'Go to Campaigns & Dispatch', kbd: 'G C', run: () => window.app?.navigate('campaigns') },
      { label: 'Go to Control Panel & Accounts', kbd: 'G S', run: () => window.app?.navigate('settings') },
      { label: 'Go to Support Center', kbd: 'G ?', run: () => window.app?.navigate('support') },
      { label: 'Connect WhatsApp (QR Pairing)', kbd: 'W Q', run: () => this.connectWhatsApp() },
      { label: 'Toggle Light / Dark Theme', kbd: 'T', run: () => window.app?.setTheme && window.app.setTheme(document.documentElement.getAttribute('data-theme') === 'void' ? 'light' : 'void', true) },
      { label: 'Check for Updates', kbd: 'U', run: () => { window.app?.navigate('settings'); window.app?.checkForUpdates && window.app.checkForUpdates(); } },
    ];
  }

  openCommandPalette() {
    const backdrop = document.getElementById('modal-command-palette');
    const input = document.getElementById('cmd-palette-input');
    if (!backdrop || !input) return;
    backdrop.classList.add('open');
    input.value = '';
    this._renderCommandItems('');
    setTimeout(() => input.focus(), 20);
  }

  closeCommandPalette() {
    const backdrop = document.getElementById('modal-command-palette');
    if (backdrop) backdrop.classList.remove('open');
  }

  _renderCommandItems(query) {
    const list = document.getElementById('cmd-palette-list');
    if (!list) return;
    const q = (query || '').trim().toLowerCase();
    const items = this._getCommands().filter((c) => !q || c.label.toLowerCase().includes(q));
    list.textContent = '';
    items.forEach((item) => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'cmd-palette-item';
      const lbl = document.createElement('span');
      lbl.textContent = item.label;
      const kbd = document.createElement('span');
      kbd.className = 'cmd-kbd';
      kbd.textContent = item.kbd;
      btn.appendChild(lbl);
      btn.appendChild(kbd);
      btn.addEventListener('click', () => {
        this.closeCommandPalette();
        item.run();
      });
      list.appendChild(btn);
    });
  }

  openDrawer(title, contentNodeOrText) {
    const backdrop = document.getElementById('studio-detail-drawer');
    const titleEl = document.getElementById('studio-drawer-title');
    const bodyEl = document.getElementById('studio-drawer-body');
    if (!backdrop || !titleEl || !bodyEl) return;
    titleEl.textContent = String(title || 'Details');
    bodyEl.textContent = '';
    if (typeof contentNodeOrText === 'string') {
      bodyEl.textContent = contentNodeOrText;
    } else if (contentNodeOrText instanceof Node) {
      bodyEl.appendChild(contentNodeOrText);
    }
    backdrop.classList.add('open');
  }

  closeDrawer() {
    const backdrop = document.getElementById('studio-detail-drawer');
    if (backdrop) backdrop.classList.remove('open');
  }

  async connectWhatsApp() {
    if (window.app && typeof window.app.openQrPairingModal === 'function') {
      window.app.openQrPairingModal({ skipConnect: true });
    }
    try {
      const res = await apiRequest('/api/whatsapp/connect', { method: 'POST', body: {} });
      if (res && res.status === 'already_connected') {
        if (window.app?.closeQrPairingModal) window.app.closeQrPairingModal();
        if (window.app?.showToast) window.app.showToast('WhatsApp is already connected.', 'success');
        if (window.app?.loadBrowserConnection) await window.app.loadBrowserConnection();
        this.refreshCommandCenter();
        return;
      }
    } catch (e) {
      const msg = normalizeErrorMessage(e, 'Could not start Relay browser session.');
      if (window.app && typeof window.app.showQrPairingError === 'function') {
        window.app.showQrPairingError(msg);
      } else if (window.app?.showToast) {
        window.app.showToast(msg, 'error');
      }
    }
  }

  _initSidebarCollapse() {
    const sidebar = document.querySelector('.app-sidebar');
    const btn = document.getElementById('btn-sidebar-collapse');
    if (!sidebar || !btn) return;
    try {
      if (localStorage.getItem('relay_sidebar_collapsed') === '1') {
        sidebar.classList.add('collapsed');
      }
    } catch (_) {}
    btn.addEventListener('click', () => {
      sidebar.classList.toggle('collapsed');
      try {
        localStorage.setItem('relay_sidebar_collapsed', sidebar.classList.contains('collapsed') ? '1' : '0');
      } catch (_) {}
    });
  }

  _bindNavigationObserver() {
    document.querySelectorAll('.nav-link[data-tab]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const tab = btn.getAttribute('data-tab');
        if (tab === 'dashboard') {
          this.refreshCommandCenter();
        } else if (tab === 'support') {
          this.refreshSupportCenter();
        }
      });
    });
  }

  async _fetchJson(url) {
    try {
      return await apiRequest(url);
    } catch (_) {
      return null;
    }
  }

  async refreshCommandCenter() {
    const [health, conn, contacts, templates, media, campaigns, updates] = await Promise.all([
      this._fetchJson('/api/health'),
      this._fetchJson('/api/browser-connection/live'),
      this._fetchJson('/api/contacts?limit=1'),
      this._fetchJson('/api/templates'),
      this._fetchJson('/api/media'),
      this._fetchJson('/api/campaigns'),
      this._fetchJson('/api/updates/status'),
    ]);

    const setText = (id, text) => {
      const el = document.getElementById(id);
      if (el) el.textContent = String(text);
    };

    if (conn) {
      const waState = (conn.state || conn.status || '').toLowerCase();
      const waConnected = Boolean(conn.authenticated || waState === 'connected' || waState === 'ready');
      setText('cc-wa-status', waConnected ? 'Connected' : (conn.state_label || 'Disconnected'));
      const hero = document.getElementById('studio-hero-bar');
      const heroHeading = document.getElementById('dash-ready-heading');
      const heroSub = document.getElementById('dash-ready-sub');
      const heroBadge = document.getElementById('dash-conn-badge');
      const heroBtn = document.getElementById('dash-hero-action-btn');
      if (hero) {
        hero.classList.toggle('is-connected', waConnected);
        hero.classList.toggle('is-disconnected', !waConnected);
      }
      if (waConnected) {
        if (heroHeading) heroHeading.textContent = 'WhatsApp Connected — Ready to Dispatch';
        if (heroSub) heroSub.textContent = 'Your isolated Relay browser session is active and verified.';
        if (heroBadge) heroBadge.textContent = 'Connected';
        if (heroBtn) {
          heroBtn.textContent = 'New Campaign';
          heroBtn.onclick = () => window.app?.navigate('campaigns');
        }
      } else {
        if (heroHeading) heroHeading.textContent = 'WhatsApp Disconnected';
        if (heroSub) heroSub.textContent = 'Connect your WhatsApp account via one-click QR pairing before dispatching campaigns.';
        if (heroBadge) heroBadge.textContent = 'Action Required';
        if (heroBtn) {
          heroBtn.textContent = 'Connect WhatsApp';
          heroBtn.onclick = () => this.connectWhatsApp();
        }
      }
    } else if (health) {
      setText('cc-wa-status', 'Disconnected');
    }
    if (health) {
      setText('cc-wa-sub', health.version ? `Relay Studio v${health.version}` : 'Local Workspace');
    }

    if (contacts) {
      const total = typeof contacts.total === 'number'
        ? contacts.total
        : typeof contacts.count === 'number'
        ? contacts.count
        : Array.isArray(contacts.contacts)
        ? contacts.contacts.length
        : Array.isArray(contacts)
        ? contacts.length
        : '—';
      setText('cc-contacts-count', total);
    }

    if (Array.isArray(templates)) {
      setText('cc-templates-count', templates.length);
    }

    if (Array.isArray(media)) {
      setText('cc-media-count', media.length);
    }

    if (Array.isArray(campaigns)) {
      const active = campaigns.filter((c) => ['RUNNING', 'QUEUED', 'PAUSED'].includes(c.status)).length;
      setText('cc-campaigns-active', active);
      setText('cc-campaigns-total', `${campaigns.length} total campaigns`);
    }

    if (updates) {
      const statusMap = {
        idle: 'Not checked',
        not_checked: 'Not checked',
        checking: 'Checking...',
        update_available: 'Update available',
        downloading: 'Downloading...',
        verifying: 'Verifying...',
        ready: 'Ready to install',
        up_to_date: 'Up to date',
        failed: 'Check failed',
        offline: 'Offline',
      };
      const statusText = statusMap[updates.status] || 'Not checked';
      setText('cc-update-status', statusText);
      setText('cc-update-channel', `Channel: ${updates.channel || 'beta'}`);
    }
  }

  async refreshSupportCenter() {
    const [health, updates] = await Promise.all([
      this._fetchJson('/api/health'),
      this._fetchJson('/api/updates/status'),
    ]);

    const setText = (id, text) => {
      const el = document.getElementById(id);
      if (el) el.textContent = String(text);
    };

    if (health) {
      setText('support-version', `v${health.version || '3.0.0-beta.1'}`);
    }
    if (updates) {
      setText('support-device-id', updates.installation_id || 'Unavailable');
      setText('support-channel', updates.channel || 'beta');
    }
  }
}

const studioShell = new RelayStudioShell();
window.studioShell = studioShell;
if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', () => studioShell.init());
} else {
  studioShell.init();
}

RelayStudioShell.prototype.exitApplication = async function () {
  try {
    const res = await fetch('/api/system/shutdown', { method: 'POST' });
    if (res.status === 409) {
      const data = await res.json().catch(() => ({}));
      if (window.app && window.app.showToast) {
        window.app.showToast(data.detail || 'Cannot exit while a campaign is running.', 'error');
      }
      return;
    }
    if (window.app && window.app.showToast) {
      window.app.showToast('Relay Studio is shutting down cleanly...', 'info');
    }
  } catch (_) {}
};

RelayStudioShell.prototype.switchAuthMethod = function (method) {
  const methods = ['qr', 'phone', 'browser'];
  methods.forEach((m) => {
    const pane = document.getElementById(`auth-pane-${m}`);
    if (pane) pane.style.display = m === method ? 'block' : 'none';
  });
  document.querySelectorAll('.auth-method-tab').forEach((btn) => {
    const isSelected = btn.getAttribute('data-auth-tab') === method;
    btn.classList.toggle('btn-primary', isSelected);
    btn.classList.toggle('btn-secondary', !isSelected);
    btn.classList.toggle('active', isSelected);
  });
  if (method !== 'qr') {
    const img = document.getElementById('qr-pairing-img');
    if (img) { img.style.display = 'none'; img.src = ''; }
  } else if (window.app && !window.app._qrPollTimer) {
    window.app._pollQrCode();
    window.app._qrPollTimer = setInterval(() => window.app._pollQrCode(), 1500);
  }
};

RelayStudioShell.prototype.requestPhoneCode = async function () {
  const cc = document.getElementById('auth-phone-cc')?.value || '';
  const raw = (document.getElementById('auth-phone-number')?.value || '').trim();
  const statusEl = document.getElementById('auth-phone-status');
  const codeWrap = document.getElementById('auth-phone-code-wrap');
  const codeVal = document.getElementById('auth-phone-code-val');
  const btn = document.getElementById('btn-auth-gen-code');

  const fullPhone = raw.startsWith('+') ? raw : `${cc}${raw.replace(/\D/g, '')}`;
  if (fullPhone.replace(/\D/g, '').length < 8) {
    if (statusEl) statusEl.textContent = 'Enter a valid phone number with country code.';
    return;
  }
  if (btn) { btn.disabled = true; btn.textContent = 'Requesting code...'; }
  if (statusEl) statusEl.textContent = 'Preparing isolated browser and requesting pairing code...';
  try {
    const res = await apiRequest('/api/whatsapp/pair-phone', { method: 'POST', body: { phone_number: fullPhone } });
    if (res && res.code && codeWrap && codeVal) {
      codeVal.textContent = res.code;
      codeWrap.style.display = 'block';
      if (statusEl) statusEl.textContent = 'Awaiting pairing code confirmation on your phone...';
    } else {
      if (statusEl) statusEl.textContent = res?.message || 'Pairing code requested.';
    }
  } catch (e) {
    if (statusEl) statusEl.textContent = normalizeErrorMessage(e, 'Could not generate pairing code.');
  } finally {
    if (btn) { btn.disabled = false; btn.textContent = 'Generate Pairing Code'; }
  }
};

RelayStudioShell.prototype.copyPhoneCode = function () {
  const code = document.getElementById('auth-phone-code-val')?.textContent?.trim();
  if (code && navigator.clipboard) {
    navigator.clipboard.writeText(code).catch(() => {});
    if (window.app?.showToast) window.app.showToast('Pairing code copied.', 'success');
  }
};

RelayStudioShell.prototype.openWhatsAppWebBrowser = async function () {
  const btn = document.getElementById('btn-auth-open-browser');
  const statusEl = document.getElementById('auth-browser-status');
  if (btn) { btn.disabled = true; btn.textContent = 'Opening Browser...'; }
  if (statusEl) statusEl.textContent = 'Launching and focusing Relay isolated browser...';
  try {
    const res = await apiRequest('/api/whatsapp/open-browser', { method: 'POST', body: {} });
    if (res && res.stage === 'connected') {
      if (window.app?.closeQrPairingModal) window.app.closeQrPairingModal();
      if (window.app?.showToast) window.app.showToast('WhatsApp is already connected!', 'success');
      this.refreshCommandCenter();
      return;
    }
    if (statusEl) {
      statusEl.textContent = res?.window_visible
        ? 'WhatsApp Web is open in Relay’s browser window. Complete login there — Relay Studio will detect it automatically.'
        : 'Browser started. Check your Windows taskbar for the Relay Chrome window.';
    }
  } catch (e) {
    if (statusEl) statusEl.textContent = normalizeErrorMessage(e, 'Could not open WhatsApp Web browser.');
  } finally {
    if (btn) { btn.disabled = false; btn.textContent = 'Open WhatsApp Web'; }
  }
};

RelayStudioShell.prototype.refreshAuthDiagnostics = async function () {
  const el = document.getElementById('auth-tech-diag');
  if (!el) return;
  const live = await this._fetchJson('/api/browser-connection/live');
  if (!live) {
    el.textContent = 'Unable to load diagnostics from Relay backend.';
    return;
  }
  const dd = live.diagnostic_details || {};
  const lines = [
    `Browser: ${live.browser_name || live.browser || 'Unknown'}`,
    `State: ${live.state_label || live.state || 'unknown'} (${live.failure_category || 'none'})`,
    `Profile: ${dd.profile_path || '__dedicated__'} (${dd.condition || 'UNKNOWN'})`,
    `Driver / Error: ${dd.safe_error_reason || live.error_detail || 'None'}`,
    `Recovery: ${dd.conflict_type && dd.conflict_type !== 'none' ? 'Close conflicting browser or use Dedicated session' : 'Click Retry or Open Browser'}`,
  ];
  el.textContent = lines.join('\n');
};

RelayStudioShell.prototype.copyAuthDiagnostics = function () {
  const text = document.getElementById('auth-tech-diag')?.textContent?.trim();
  if (text && navigator.clipboard) {
    navigator.clipboard.writeText(text).catch(() => {});
    if (window.app?.showToast) window.app.showToast('Sanitized diagnostics copied.', 'success');
  }
};
