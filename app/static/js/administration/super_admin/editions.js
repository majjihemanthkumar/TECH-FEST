/**
 * POLY TECHFEST 2026–27 — SUPER ADMIN
 * Edition Management & Lifecycle Controller (Phase 4)
 * Handles client-side modals, CRUD submissions, lifecycle state transitions, and audit logs.
 */

document.addEventListener('DOMContentLoaded', function () {
  // Setup modal dismissal on backdrop click
  document.querySelectorAll('.modal-overlay').forEach(function (overlay) {
    overlay.addEventListener('click', function (e) {
      if (e.target === overlay) {
        closeModal(overlay.id);
      }
    });
  });

  // Setup modal dismissal on Escape key
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') {
      document.querySelectorAll('.modal-overlay:not(.modal-hidden)').forEach(function (modal) {
        closeModal(modal.id);
      });
      closeAllDropdowns();
    }
  });

  // Close action dropdowns when clicking outside
  document.addEventListener('click', function (e) {
    if (!e.target.closest('.action-dropdown-wrap')) {
      closeAllDropdowns();
    }
  });
});

/**
 * Open a modal by DOM ID
 */
function openModal(modalId) {
  const modal = document.getElementById(modalId);
  if (!modal) return;
  modal.classList.remove('modal-hidden');
  modal.classList.remove('is-hidden');
  modal.setAttribute('aria-hidden', 'false');
  document.body.style.overflow = 'hidden';

  // Auto-focus first input if exists
  const firstInput = modal.querySelector('input:not([type=hidden]), button:not(.modal-close-btn)');
  if (firstInput) {
    setTimeout(function () {
      firstInput.focus();
    }, 100);
  }
}

/**
 * Close a modal by DOM ID
 */
function closeModal(modalId) {
  const modal = document.getElementById(modalId);
  if (!modal) return;
  modal.classList.add('modal-hidden');
  modal.setAttribute('aria-hidden', 'true');
  document.body.style.overflow = '';

  // Clear modal alerts
  const alertBox = modal.querySelector('[id$="-alert"]');
  if (alertBox) {
    alertBox.style.display = 'none';
    alertBox.textContent = '';
  }
}

/**
 * Show a banner alert on the main editions page
 */
function showEditionAlert(message, isSuccess) {
  const alertBox = document.getElementById('edition-page-alert');
  if (!alertBox) return;

  alertBox.style.display = 'flex';
  alertBox.className = 'admin-notice-banner ' + (isSuccess ? 'notice-info' : 'notice-warning');
  alertBox.innerHTML = `
    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
      ${isSuccess 
        ? '<polyline points="20 6 9 17 4 12"/>' 
        : '<circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/>'}
    </svg>
    <span>${message}</span>
  `;

  window.scrollTo({ top: 0, behavior: 'smooth' });
}

/**
 * Trigger Open Create Edition Modal
 */
function openCreateEditionModal() {
  const form = document.getElementById('form-create-edition');
  if (form) form.reset();
  const alertBox = document.getElementById('create-edition-alert');
  if (alertBox) alertBox.style.display = 'none';
  openModal('modal-create-edition');
}

/**
 * Handle Create Edition Submission
 */
async function handleCreateEdition(event) {
  event.preventDefault();
  const codeInput = document.getElementById('create-edition-code');
  const nameInput = document.getElementById('create-edition-name');
  const activeInput = document.getElementById('create-edition-active');
  const alertBox = document.getElementById('create-edition-alert');
  const submitBtn = document.getElementById('btn-submit-create-edition');

  const payload = {
    code: (codeInput.value || '').trim(),
    name: (nameInput.value || '').trim(),
    is_active: activeInput ? activeInput.checked : false,
  };

  if (!payload.code || !payload.name) {
    if (alertBox) {
      alertBox.style.display = 'block';
      alertBox.style.background = '#FEF2F2';
      alertBox.style.border = '1px solid #FECACA';
      alertBox.style.color = '#B91C1C';
      alertBox.textContent = 'Please enter both an academic code and a display name.';
    }
    return;
  }

  submitBtn.disabled = true;
  const originalText = submitBtn.textContent;
  submitBtn.textContent = 'Creating...';

  try {
    const response = await fetch('/api/admin/editions', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Accept': 'application/json',
      },
      body: JSON.stringify(payload),
    });

    const data = await response.json();

    if (!response.ok) {
      const errorMsg = data.detail || 'Failed to create competition season.';
      if (alertBox) {
        alertBox.style.display = 'block';
        alertBox.style.background = '#FEF2F2';
        alertBox.style.border = '1px solid #FECACA';
        alertBox.style.color = '#B91C1C';
        alertBox.textContent = typeof errorMsg === 'string' ? errorMsg : JSON.stringify(errorMsg);
      }
      submitBtn.disabled = false;
      submitBtn.textContent = originalText;
      return;
    }

    closeModal('modal-create-edition');
    showEditionAlert(`Successfully created season "${data.name}" (${data.code}).`, true);
    setTimeout(function () {
      window.location.reload();
    }, 600);
  } catch (err) {
    if (alertBox) {
      alertBox.style.display = 'block';
      alertBox.style.background = '#FEF2F2';
      alertBox.style.border = '1px solid #FECACA';
      alertBox.style.color = '#B91C1C';
      alertBox.textContent = 'Network or server error while creating season.';
    }
    submitBtn.disabled = false;
    submitBtn.textContent = originalText;
  }
}

/**
 * Open Edit Edition Modal with prefilled values
 */
function openEditEditionModal(id, code, name, isActive) {
  document.getElementById('edit-edition-id').value = id;
  document.getElementById('edit-edition-code').value = code || '';
  document.getElementById('edit-edition-name').value = name || '';
  
  const activeCheckbox = document.getElementById('edit-edition-active');
  if (activeCheckbox) {
    activeCheckbox.checked = Boolean(isActive);
  }

  const alertBox = document.getElementById('edit-edition-alert');
  if (alertBox) alertBox.style.display = 'none';

  openModal('modal-edit-edition');
}

/**
 * Handle Edit Edition Submission
 */
async function handleEditEdition(event) {
  event.preventDefault();
  const id = document.getElementById('edit-edition-id').value;
  const codeInput = document.getElementById('edit-edition-code');
  const nameInput = document.getElementById('edit-edition-name');
  const activeInput = document.getElementById('edit-edition-active');
  const alertBox = document.getElementById('edit-edition-alert');
  const submitBtn = document.getElementById('btn-submit-edit-edition');

  const payload = {
    code: (codeInput.value || '').trim(),
    name: (nameInput.value || '').trim(),
    is_active: activeInput ? activeInput.checked : false,
  };

  submitBtn.disabled = true;
  const originalText = submitBtn.textContent;
  submitBtn.textContent = 'Saving...';

  try {
    const response = await fetch(`/api/admin/editions/${id}`, {
      method: 'PUT',
      headers: {
        'Content-Type': 'application/json',
        'Accept': 'application/json',
      },
      body: JSON.stringify(payload),
    });

    const data = await response.json();

    if (!response.ok) {
      const errorMsg = data.detail || 'Failed to update competition season.';
      if (alertBox) {
        alertBox.style.display = 'block';
        alertBox.style.background = '#FEF2F2';
        alertBox.style.border = '1px solid #FECACA';
        alertBox.style.color = '#B91C1C';
        alertBox.textContent = typeof errorMsg === 'string' ? errorMsg : JSON.stringify(errorMsg);
      }
      submitBtn.disabled = false;
      submitBtn.textContent = originalText;
      return;
    }

    closeModal('modal-edit-edition');
    showEditionAlert(`Successfully updated season "${data.name}".`, true);
    setTimeout(function () {
      window.location.reload();
    }, 600);
  } catch (err) {
    if (alertBox) {
      alertBox.style.display = 'block';
      alertBox.style.background = '#FEF2F2';
      alertBox.style.border = '1px solid #FECACA';
      alertBox.style.color = '#B91C1C';
      alertBox.textContent = 'Network or server error while updating season.';
    }
    submitBtn.disabled = false;
    submitBtn.textContent = originalText;
  }
}

/**
 * General Lifecycle Action Execution
 */
let pendingLifecycleAction = null;

function setupConfirmModal(title, messageHtml, warningHtml, actionFn, confirmBtnText = 'Confirm', confirmBtnClass = 'btn-primary') {
  document.getElementById('modal-confirm-title').textContent = title;
  document.getElementById('confirm-action-message').innerHTML = messageHtml;
  
  const warningEl = document.getElementById('confirm-action-warning');
  if (warningHtml) {
    warningEl.style.display = 'block';
    warningEl.innerHTML = warningHtml;
  } else {
    warningEl.style.display = 'none';
  }

  const execBtn = document.getElementById('btn-modal-confirm-execute');
  execBtn.textContent = confirmBtnText;
  execBtn.className = `btn ${confirmBtnClass} btn-sm`;

  pendingLifecycleAction = actionFn;
  execBtn.onclick = async function () {
    if (typeof pendingLifecycleAction === 'function') {
      execBtn.disabled = true;
      const prevText = execBtn.textContent;
      execBtn.textContent = 'Processing...';
      try {
        await pendingLifecycleAction();
      } finally {
        execBtn.disabled = false;
        execBtn.textContent = prevText;
      }
    }
  };

  openModal('modal-confirm-action');
}

/**
 * Confirm and Activate Season
 */
function confirmActivateEdition(id, name, code) {
  setupConfirmModal(
    'Activate Competition Season',
    `Are you sure you want to activate <strong>${name} (${code})</strong>?`,
    '<strong>System Invariant:</strong> Only one season can be active at a time. Activating this season will automatically deactivate the currently active competition season.',
    async function () {
      const response = await fetch(`/api/admin/editions/${id}/activate`, {
        method: 'POST',
        headers: { 'Accept': 'application/json' },
      });
      const data = await response.json();
      if (!response.ok) {
        alert(data.detail || 'Failed to activate season.');
        return;
      }
      closeModal('modal-confirm-action');
      showEditionAlert(`Season "${data.name}" is now the ACTIVE competition season.`, true);
      setTimeout(() => window.location.reload(), 600);
    },
    'Activate Season',
    'btn-primary'
  );
}

/**
 * Confirm and Deactivate Season
 */
function confirmDeactivateEdition(id, name, code) {
  setupConfirmModal(
    'Deactivate Competition Season',
    `Are you sure you want to deactivate <strong>${name} (${code})</strong>?`,
    'Deactivating this season means no season will be marked active until a new one is explicitly activated.',
    async function () {
      const response = await fetch(`/api/admin/editions/${id}/deactivate`, {
        method: 'POST',
        headers: { 'Accept': 'application/json' },
      });
      const data = await response.json();
      if (!response.ok) {
        alert(data.detail || 'Failed to deactivate season.');
        return;
      }
      closeModal('modal-confirm-action');
      showEditionAlert(`Season "${data.name}" has been deactivated.`, true);
      setTimeout(() => window.location.reload(), 600);
    },
    'Deactivate Season',
    'btn-warning'
  );
}

/**
 * Confirm and Freeze Season
 */
function confirmFreezeEdition(id, name, code) {
  setupConfirmModal(
    'Freeze Competition Season',
    `Are you sure you want to freeze <strong>${name} (${code})</strong>?`,
    'Freezing will prevent any further student registrations or project modifications while preserving administrative review and evaluation scoring.',
    async function () {
      const response = await fetch(`/api/admin/editions/${id}/freeze`, {
        method: 'POST',
        headers: { 'Accept': 'application/json' },
      });
      const data = await response.json();
      if (!response.ok) {
        alert(data.detail || 'Failed to freeze season.');
        return;
      }
      closeModal('modal-confirm-action');
      showEditionAlert(`Season "${data.name}" is now frozen.`, true);
      setTimeout(() => window.location.reload(), 600);
    },
    'Freeze Season',
    'btn-secondary'
  );
}

/**
 * Confirm and Archive Season
 */
function confirmArchiveEdition(id, name, code) {
  setupConfirmModal(
    'Permanently Archive Season',
    `Are you sure you want to permanently archive <strong>${name} (${code})</strong>?`,
    '<strong>Warning:</strong> Archiving is a permanent lifecycle transition. Once archived, the season cannot be reactivated and its configuration becomes immutable. Historical data remains available for read-only audits.',
    async function () {
      const response = await fetch(`/api/admin/editions/${id}/archive`, {
        method: 'POST',
        headers: { 'Accept': 'application/json' },
      });
      const data = await response.json();
      if (!response.ok) {
        alert(data.detail || 'Failed to archive season.');
        return;
      }
      closeModal('modal-confirm-action');
      showEditionAlert(`Season "${data.name}" has been permanently archived.`, true);
      setTimeout(() => window.location.reload(), 600);
    },
    'Archive Season',
    'btn-danger'
  );
}

/**
 * Fetch and Display Edition Details & Statistics Modal
 */
async function openEditionDetailsModal(id) {
  openModal('modal-details-edition');
  
  // Set placeholders
  document.getElementById('details-ed-name').textContent = 'Loading details...';
  document.getElementById('details-ed-code').textContent = '...';
  document.getElementById('details-ed-zones').textContent = '...';
  document.getElementById('details-ed-institutions').textContent = '...';
  document.getElementById('details-ed-projects').textContent = '...';
  document.getElementById('details-ed-events').textContent = '...';
  document.getElementById('details-ed-created').textContent = '...';
  document.getElementById('details-ed-archived').textContent = '...';
  document.getElementById('details-ed-status-badge').innerHTML = '';

  try {
    const response = await fetch(`/api/admin/editions/${id}`);
    if (!response.ok) {
      document.getElementById('details-ed-name').textContent = 'Error loading season details';
      return;
    }

    const data = await response.json();
    document.getElementById('details-ed-name').textContent = data.name;
    document.getElementById('details-ed-code').textContent = data.code;
    document.getElementById('details-ed-zones').textContent = (data.zones_count || 0).toLocaleString();
    document.getElementById('details-ed-institutions').textContent = (data.institutions_count || 0).toLocaleString();
    document.getElementById('details-ed-projects').textContent = (data.projects_count || 0).toLocaleString();
    document.getElementById('details-ed-events').textContent = (data.events_count || 0).toLocaleString();
    document.getElementById('details-ed-created').textContent = data.created_at ? new Date(data.created_at).toLocaleString('en-IN') : 'N/A';
    document.getElementById('details-ed-archived').textContent = data.archived_at ? new Date(data.archived_at).toLocaleString('en-IN') : 'Not Archived (Live / Historic)';

    const badgeContainer = document.getElementById('details-ed-status-badge');
    if (data.archived_at) {
      badgeContainer.innerHTML = '<span class="badge badge-archived">Archived</span>';
    } else if (data.is_active) {
      badgeContainer.innerHTML = '<span class="badge badge-active">Active Season</span>';
    } else {
      badgeContainer.innerHTML = '<span class="badge badge-inactive">Inactive</span>';
    }
  } catch (err) {
    document.getElementById('details-ed-name').textContent = 'Network error fetching season details';
  }
}

/**
 * Fetch and Display Edition History Modal
 */
async function openEditionHistoryModal(id, editionName) {
  openModal('modal-history-edition');
  const loadingEl = document.getElementById('history-loading');
  const containerEl = document.getElementById('history-container');
  const logsListEl = document.getElementById('history-logs-list');
  const emptyEl = document.getElementById('history-empty');

  loadingEl.style.display = 'block';
  containerEl.style.display = 'none';
  logsListEl.innerHTML = '';
  emptyEl.style.display = 'none';

  if (editionName) {
    document.getElementById('modal-history-title').textContent = `Audit History: ${editionName}`;
  } else {
    document.getElementById('modal-history-title').textContent = 'Edition Audit History';
  }

  try {
    const response = await fetch(`/api/admin/editions/${id}/history`);
    if (!response.ok) {
      loadingEl.textContent = 'Failed to load audit history.';
      return;
    }

    const logs = await response.json();
    loadingEl.style.display = 'none';
    containerEl.style.display = 'block';

    if (!Array.isArray(logs) || logs.length === 0) {
      emptyEl.style.display = 'flex';
      return;
    }

    logsListEl.innerHTML = logs.map(function (log) {
      const ts = log.timestamp ? new Date(log.timestamp).toLocaleString('en-IN') : 'Unknown Date';
      const actor = log.user_name || 'System Administrator';
      const action = log.action || 'MUTATION';

      let actionClass = 'badge-neutral';
      if (action.includes('ACTIVATE')) actionClass = 'badge-success';
      else if (action.includes('DEACTIVATE')) actionClass = 'badge-warning';
      else if (action.includes('ARCHIVE')) actionClass = 'badge-danger';
      else if (action.includes('FREEZE')) actionClass = 'badge-info';

      return `
        <div class="admin-activity-item" style="padding: 0.85rem 0; border-bottom: 1px solid var(--border-subtle, #E2E8F0);">
          <div style="display: flex; justify-content: space-between; align-items: flex-start; gap: 0.75rem;">
            <div>
              <span class="badge ${actionClass}" style="margin-right: 0.5rem; font-size: 0.75rem;">${action}</span>
              <strong style="color: #0F172A; font-size: 0.875rem;">By ${actor}</strong>
            </div>
            <span style="font-size: 0.75rem; color: #64748B;">${ts}</span>
          </div>
          ${log.after_state ? `
            <div style="margin-top: 0.4rem; font-size: 0.775rem; color: #475569; font-family: var(--font-mono, monospace); background: #F8FAFC; padding: 0.4rem 0.6rem; border-radius: 4px; overflow-x: auto;">
              ${escapeHtml(typeof log.after_state === 'object' ? JSON.stringify(log.after_state) : String(log.after_state))}
            </div>
          ` : ''}
        </div>
      `;
    }).join('');
  } catch (err) {
    loadingEl.textContent = 'Network error loading audit history.';
  }
}

/**
 * Basic HTML escaping helper
 */
function escapeHtml(str) {
  if (!str) return '';
  return str
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#039;');
}

/**
 * Toggle Action Dropdown Menu
 */
function toggleActionDropdown(editionId, event) {
  if (event) {
    event.stopPropagation();
  }
  const targetMenu = document.getElementById(`dropdown-menu-${editionId}`);
  if (!targetMenu) return;
  const isCurrentlyOpen = targetMenu.classList.contains('show');

  // Close all other dropdowns first
  closeAllDropdowns();

  if (!isCurrentlyOpen) {
    targetMenu.classList.add('show');
    const toggleBtn = document.getElementById(`btn-dropdown-${editionId}`);
    if (toggleBtn) {
      toggleBtn.setAttribute('aria-expanded', 'true');
    }
  }
}

/**
 * Close all active dropdown menus
 */
function closeAllDropdowns() {
  document.querySelectorAll('.action-dropdown-menu.show').forEach(function (menu) {
    menu.classList.remove('show');
  });
  document.querySelectorAll('.btn-action-more[aria-expanded="true"]').forEach(function (btn) {
    btn.setAttribute('aria-expanded', 'false');
  });
}

