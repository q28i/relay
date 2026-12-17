// Relay Studio — Modular Workspace Shell & Command Center Hydration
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
      const res = await fetch(url);
      if (!res.ok) return null;
      return await res.json();
    } catch (_) {
      return null;
    }
  }

  async refreshCommandCenter() {
    const [health, contacts, templates, media, campaigns, updates] = await Promise.all([
      this._fetchJson('/api/health'),
      this._fetchJson('/api/contacts/count'),
      this._fetchJson('/api/templates'),
      this._fetchJson('/api/media'),
      this._fetchJson('/api/campaigns'),
      this._fetchJson('/api/updates/status'),
    ]);

    const setText = (id, text) => {
      const el = document.getElementById(id);
      if (el) el.textContent = String(text);
    };

    if (health) {
      const waConnected = Boolean(health.whatsapp_connected || health.session_active);
      setText('cc-wa-status', waConnected ? 'Connected' : 'Disconnected');
      setText('cc-wa-sub', health.version ? `Relay Studio v${health.version}` : 'Local Workspace');
    }

    if (contacts && typeof contacts.count === 'number') {
      setText('cc-contacts-count', contacts.count);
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
      const statusText = updates.status === 'ready'
        ? 'Update Ready'
        : updates.status === 'update_available'
        ? 'Update Available'
        : 'Up to Date';
      setText('cc-update-status', statusText);
      setText('cc-update-channel', `Channel: ${updates.channel || 'stable'}`);
    }
  }

  async refreshSupportCenter() {
    const [health, identity] = await Promise.all([
      this._fetchJson('/api/health'),
      this._fetchJson('/api/device/identity'),
    ]);

    const setText = (id, text) => {
      const el = document.getElementById(id);
      if (el) el.textContent = String(text);
    };

    if (health) {
      setText('support-version', `v${health.version || '3.0.0-beta.1'}`);
    }
    if (identity) {
      setText('support-device-id', identity.installation_id || 'Unavailable');
      setText('support-channel', identity.update_channel || 'stable');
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
