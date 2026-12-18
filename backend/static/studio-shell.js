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
    this.refreshCommandCenter();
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
