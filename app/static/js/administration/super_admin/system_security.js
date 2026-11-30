/**
 * POLYTECHFEST 2026–27 — Super Admin System & Security Telemetry
 * File: app/static/js/administration/super_admin/system_security.js
 * Strictly Vanilla ES6 JavaScript • Zero External Dependencies
 */

document.addEventListener('DOMContentLoaded', () => {
  initTelemetryControls();
});

function initTelemetryControls() {
  const refreshBtn = document.getElementById('btn-refresh-telemetry');
  if (refreshBtn) {
    refreshBtn.addEventListener('click', () => {
      refreshSystemTelemetry(true);
    });
  }
}

/**
 * Fetch live telemetry from /health and /api/admin/security/health
 * and update live indicators dynamically.
 */
async function refreshSystemTelemetry(isManual = false) {
  const refreshBtn = document.getElementById('btn-refresh-telemetry');
  const lastCheckedEl = document.getElementById('telemetry-last-checked');
  const summaryBadge = document.getElementById('live-status-summary-badge');
  const dbStatusBadge = document.getElementById('status-badge-database');
  const dbProbeText = document.getElementById('status-probe-database');
  const alembicBadge = document.getElementById('status-badge-alembic');
  const alembicHeadEl = document.getElementById('telemetry-alembic-head');
  const appStatusBadge = document.getElementById('status-badge-app');

  if (refreshBtn) {
    refreshBtn.disabled = true;
    const icon = refreshBtn.querySelector('.refresh-icon');
    if (icon) icon.classList.add('rotating');
  }

  try {
    // 1. Fetch public health probe
    const healthPromise = fetch('/health', {
      headers: { 'Accept': 'application/json' },
      cache: 'no-store'
    });

    // 2. Fetch Super Admin security telemetry
    const securityPromise = fetch('/api/admin/security/health', {
      headers: { 'Accept': 'application/json' },
      cache: 'no-store'
    });

    const [healthRes, securityRes] = await Promise.all([healthPromise, securityPromise]);

    let healthData = null;
    let securityData = null;

    if (healthRes.ok) {
      healthData = await healthRes.json();
    }
    if (securityRes.ok) {
      securityData = await securityRes.json();
    }

    const now = new Date();
    const timeString = now.toLocaleTimeString('en-IN', {
      timeZone: 'Asia/Kolkata',
      hour12: false,
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit'
    });
    const dateString = now.toLocaleDateString('en-GB', {
      timeZone: 'Asia/Kolkata',
      day: '2-digit',
      month: 'short',
      year: 'numeric'
    });

    if (lastCheckedEl) {
      lastCheckedEl.textContent = `${dateString}, ${timeString} IST`;
    }

    // Update Database Status
    const dbConnected = (healthData && healthData.database_connected) || (securityData && securityData.status === 'HEALTHY');
    if (dbStatusBadge) {
      if (dbConnected) {
        dbStatusBadge.className = 'badge badge-success';
        dbStatusBadge.textContent = 'Healthy';
      } else {
        dbStatusBadge.className = 'badge badge-danger';
        dbStatusBadge.textContent = 'Degraded';
      }
    }
    if (dbProbeText) {
      dbProbeText.textContent = dbConnected ? 'SELECT 1 Response: 200 OK' : 'Probe Error: Database Unreachable';
    }

    // Update Alembic Revision
    if (securityData && securityData.database_alembic_head) {
      if (alembicHeadEl) {
        alembicHeadEl.textContent = securityData.database_alembic_head;
      }
      if (alembicBadge) {
        alembicBadge.className = 'badge badge-success';
        alembicBadge.textContent = 'Operational';
      }
    }

    // Update Application Status
    if (appStatusBadge) {
      appStatusBadge.className = 'badge badge-success';
      appStatusBadge.textContent = 'Healthy';
    }

    // Overall Summary Badge
    if (summaryBadge) {
      if (dbConnected) {
        summaryBadge.className = 'badge badge-success';
        summaryBadge.innerHTML = '<span class="status-dot status-dot-success"></span> All Systems Operational';
      } else {
        summaryBadge.className = 'badge badge-warning';
        summaryBadge.innerHTML = '<span class="status-dot status-dot-warning"></span> Infrastructure Degraded';
      }
    }

    if (isManual) {
      showTelemetryNotification('System telemetry refreshed successfully.', 'success');
    }
  } catch (err) {
    console.error('Error fetching live system telemetry:', err);
    if (summaryBadge) {
      summaryBadge.className = 'badge badge-warning';
      summaryBadge.innerHTML = '<span class="status-dot status-dot-warning"></span> Telemetry Probe Warning';
    }
    if (isManual) {
      showTelemetryNotification('Could not reach telemetry probes. Check server status.', 'error');
    }
  } finally {
    if (refreshBtn) {
      refreshBtn.disabled = false;
      const icon = refreshBtn.querySelector('.refresh-icon');
      if (icon) icon.classList.remove('rotating');
    }
  }
}

function showTelemetryNotification(message, type = 'info') {
  const notifEl = document.getElementById('telemetry-toast');
  if (!notifEl) return;

  notifEl.textContent = message;
  notifEl.className = `telemetry-toast toast-${type} is-visible`;

  setTimeout(() => {
    notifEl.classList.remove('is-visible');
  }, 3500);
}

// Expose to window for testability
window.refreshSystemTelemetry = refreshSystemTelemetry;
window.initTelemetryControls = initTelemetryControls;
