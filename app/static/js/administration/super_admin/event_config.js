/**
 * POLYTECHFEST 2026–27 — Super Admin Event & Evaluation Configuration
 * File: app/static/js/administration/super_admin/event_config.js
 * Strictly Vanilla ES6 JavaScript • Zero External Dependencies
 */

document.addEventListener('DOMContentLoaded', () => {
  initEventConfigTabs();
  initModalBackdropHandlers();
});

// =========================================================================
// 1. Tab Navigation & Hash Routing
// =========================================================================
function initEventConfigTabs() {
  const hash = window.location.hash.replace('#', '');
  if (hash === 'rubric' || hash === 'scoring') {
    switchEventConfigTab(hash);
  } else {
    switchEventConfigTab('events');
  }

  window.addEventListener('hashchange', () => {
    const currentHash = window.location.hash.replace('#', '');
    if (['events', 'rubric', 'scoring'].includes(currentHash)) {
      switchEventConfigTab(currentHash);
    }
  });
}

function switchEventConfigTab(tabName) {
  const tabs = ['events', 'rubric', 'scoring'];
  tabs.forEach(tab => {
    const btn = document.getElementById(`tab-btn-${tab}`);
    const pane = document.getElementById(`tab-pane-${tab}`);
    if (tab === tabName) {
      if (btn) {
        btn.classList.add('active');
        btn.setAttribute('aria-selected', 'true');
      }
      if (pane) {
        pane.style.display = 'block';
        pane.classList.add('active');
      }
    } else {
      if (btn) {
        btn.classList.remove('active');
        btn.setAttribute('aria-selected', 'false');
      }
      if (pane) {
        pane.style.display = 'none';
        pane.classList.remove('active');
      }
    }
  });

  if (history.replaceState) {
    history.replaceState(null, null, `#${tabName}`);
  }
}

// =========================================================================
// 2. Event Catalog Filtering & Search
// =========================================================================
function filterEventsTable() {
  const searchInput = document.getElementById('event-search-input');
  const typeFilter = document.getElementById('event-type-filter');
  const zoneFilter = document.getElementById('event-zone-filter');

  const query = searchInput ? searchInput.value.trim().toLowerCase() : '';
  const selectedType = typeFilter ? typeFilter.value : 'ALL';
  const selectedZone = zoneFilter ? zoneFilter.value : 'ALL';

  const rows = document.querySelectorAll('.event-table-row');
  let visibleCount = 0;

  rows.forEach(row => {
    const name = row.getAttribute('data-event-name') || '';
    const type = row.getAttribute('data-event-type') || '';
    const zoneId = row.getAttribute('data-zone-id') || '';

    const matchesSearch = !query || name.includes(query);
    const matchesType = (selectedType === 'ALL') || (type === selectedType);
    const matchesZone = (selectedZone === 'ALL') || (zoneId === selectedZone);

    if (matchesSearch && matchesType && matchesZone) {
      row.style.display = '';
      visibleCount++;
    } else {
      row.style.display = 'none';
    }
  });

  const countBadge = document.getElementById('visible-events-count');
  if (countBadge) {
    countBadge.textContent = visibleCount;
  }

  const emptyFilterState = document.getElementById('events-empty-filter-state');
  const dataTableWrap = document.querySelector('.admin-data-table-wrap');

  if (rows.length > 0) {
    if (visibleCount === 0) {
      if (emptyFilterState) emptyFilterState.style.display = 'block';
      if (dataTableWrap) dataTableWrap.style.display = 'none';
    } else {
      if (emptyFilterState) emptyFilterState.style.display = 'none';
      if (dataTableWrap) dataTableWrap.style.display = 'block';
    }
  }
}

function resetEventsFilters() {
  const searchInput = document.getElementById('event-search-input');
  const typeFilter = document.getElementById('event-type-filter');
  const zoneFilter = document.getElementById('event-zone-filter');

  if (searchInput) searchInput.value = '';
  if (typeFilter) typeFilter.value = 'ALL';
  if (zoneFilter) zoneFilter.value = 'ALL';

  filterEventsTable();
}

// =========================================================================
// 3. Modal Lifecycle & Accessibility
// =========================================================================
function openModal(modalId) {
  const modal = document.getElementById(modalId);
  if (modal) {
    modal.style.display = 'flex';
    document.body.style.overflow = 'hidden';
  }
}

function closeModal(modalId) {
  const modal = document.getElementById(modalId);
  if (modal) {
    modal.style.display = 'none';
    document.body.style.overflow = '';
  }
}

function initModalBackdropHandlers() {
  const modals = document.querySelectorAll('.admin-modal-backdrop');
  modals.forEach(modal => {
    modal.addEventListener('click', (e) => {
      if (e.target === modal) {
        closeModal(modal.id);
      }
    });
  });

  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      modals.forEach(modal => {
        if (modal.style.display === 'flex') {
          closeModal(modal.id);
        }
      });
    }
  });
}

// =========================================================================
// 4. Registration Window Auto-Calculation (FRS §9.2 7-Day Window)
// =========================================================================
function autoCalculateRegistrationWindow(prefix) {
  const dateInput = document.getElementById(`${prefix}-event-date`);
  const opensInput = document.getElementById(`${prefix}-event-opens`);
  const closesInput = document.getElementById(`${prefix}-event-closes`);
  const typeSelect = document.getElementById(`${prefix}-event-type`);

  if (!dateInput || !dateInput.value) return;

  const eventDateParts = dateInput.value.split('-');
  if (eventDateParts.length !== 3) return;

  const year = parseInt(eventDateParts[0], 10);
  const month = parseInt(eventDateParts[1], 10) - 1;
  const day = parseInt(eventDateParts[2], 10);

  // Exactly 7 calendar days before event date at 00:00 IST
  const opensDate = new Date(year, month, day - 7, 0, 0, 0);

  // Closes: 1 day before event date at 23:59 IST
  const closesDate = new Date(year, month, day - 1, 23, 59, 0);

  const formatDateTimeLocal = (d) => {
    const pad = (n) => String(n).padStart(2, '0');
    return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
  };

  if (opensInput) opensInput.value = formatDateTimeLocal(opensDate);
  if (closesInput) closesInput.value = formatDateTimeLocal(closesDate);
}

function toggleEventTypeInputs(prefix) {
  const typeSelect = document.getElementById(`${prefix}-event-type`);
  const zoneWrap = document.getElementById(`${prefix}-event-zone-wrap`);
  const zoneSelect = document.getElementById(`${prefix}-event-zone-id`);

  if (!typeSelect || !zoneWrap) return;

  if (typeSelect.value === 'STATE') {
    zoneWrap.style.opacity = '0.5';
    zoneWrap.style.pointerEvents = 'none';
    if (zoneSelect) {
      zoneSelect.value = '';
      zoneSelect.removeAttribute('required');
    }
  } else {
    zoneWrap.style.opacity = '1';
    zoneWrap.style.pointerEvents = 'auto';
    if (zoneSelect) {
      zoneSelect.setAttribute('required', 'required');
    }
  }
}

// =========================================================================
// 5. Schedule Event (AJAX POST)
// =========================================================================
function openCreateEventModal() {
  const alertEl = document.getElementById('create-event-alert');
  if (alertEl) alertEl.style.display = 'none';

  const form = document.getElementById('form-create-event');
  if (form) form.reset();

  toggleEventTypeInputs('create');
  openModal('modal-create-event');
}

async function handleCreateEventSubmit(e) {
  e.preventDefault();

  const alertEl = document.getElementById('create-event-alert');
  const submitBtn = document.getElementById('btn-submit-create-event');
  if (alertEl) alertEl.style.display = 'none';

  const editionId = parseInt(document.getElementById('create-event-edition-id').value, 10);
  const name = document.getElementById('create-event-name').value.trim();
  const eventType = document.getElementById('create-event-type').value;
  const zoneSelect = document.getElementById('create-event-zone-id');
  const zoneId = (eventType === 'ZONAL' && zoneSelect && zoneSelect.value) ? parseInt(zoneSelect.value, 10) : null;
  const eventDate = document.getElementById('create-event-date').value;
  const opens = document.getElementById('create-event-opens').value;
  const closes = document.getElementById('create-event-closes').value;
  const juryCount = parseInt(document.getElementById('create-event-jury-count').value, 10);

  if (eventType === 'ZONAL' && !zoneId) {
    showAlert(alertEl, 'Zonal events require a designated competition zone.');
    return;
  }

  // Format datetimes with IST offset (+05:30)
  const opensISO = opens ? `${opens}:00+05:30` : null;
  const closesISO = closes ? `${closes}:00+05:30` : null;

  const payload = {
    edition_id: editionId,
    zone_id: zoneId,
    event_type: eventType,
    name: name,
    event_date: eventDate,
    registration_opens_at: opensISO,
    registration_closes_at: closesISO,
    required_jury_count: juryCount || 2,
  };

  if (submitBtn) {
    submitBtn.disabled = true;
    submitBtn.textContent = 'Scheduling...';
  }

  try {
    const res = await fetch('/api/admin/events', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(payload),
    });

    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      showAlert(alertEl, err.detail || `Server returned error (${res.status}).`);
      if (submitBtn) {
        submitBtn.disabled = false;
        submitBtn.textContent = 'Schedule Event';
      }
      return;
    }

    // Success: reload to render newly scheduled event with updated stats
    window.location.reload();
  } catch (err) {
    showAlert(alertEl, 'Network or server error while scheduling event. Please retry.');
    if (submitBtn) {
      submitBtn.disabled = false;
      submitBtn.textContent = 'Schedule Event';
    }
  }
}

// =========================================================================
// 6. Edit Event Details (AJAX PUT)
// =========================================================================
async function openEditEventModal(eventId) {
  const alertEl = document.getElementById('edit-event-alert');
  if (alertEl) alertEl.style.display = 'none';

  try {
    const res = await fetch(`/api/admin/events/${eventId}`);
    if (!res.ok) {
      alert(`Could not retrieve event ID ${eventId} details.`);
      return;
    }
    const data = await res.json();

    document.getElementById('edit-event-id').value = data.id;
    document.getElementById('edit-event-type').value = data.event_type;
    document.getElementById('edit-event-name').value = data.name;
    document.getElementById('edit-event-date').value = data.event_date;
    document.getElementById('edit-event-jury-count').value = data.required_jury_count;

    const formatToLocalISO = (isoStr) => {
      if (!isoStr) return '';
      return isoStr.substring(0, 16);
    };

    document.getElementById('edit-event-opens').value = formatToLocalISO(data.registration_opens_at);
    document.getElementById('edit-event-closes').value = formatToLocalISO(data.registration_closes_at);

    openModal('modal-edit-event');
  } catch (e) {
    alert('Failed to connect to server to fetch event details.');
  }
}

async function handleEditEventSubmit(e) {
  e.preventDefault();

  const alertEl = document.getElementById('edit-event-alert');
  const submitBtn = document.getElementById('btn-submit-edit-event');
  if (alertEl) alertEl.style.display = 'none';

  const eventId = parseInt(document.getElementById('edit-event-id').value, 10);
  const name = document.getElementById('edit-event-name').value.trim();
  const eventDate = document.getElementById('edit-event-date').value;
  const opens = document.getElementById('edit-event-opens').value;
  const closes = document.getElementById('edit-event-closes').value;
  const juryCount = parseInt(document.getElementById('edit-event-jury-count').value, 10);

  const opensISO = opens ? (opens.length === 16 ? `${opens}:00+05:30` : opens) : null;
  const closesISO = closes ? (closes.length === 16 ? `${closes}:00+05:30` : closes) : null;

  const payload = {
    name: name,
    event_date: eventDate,
    registration_opens_at: opensISO,
    registration_closes_at: closesISO,
    required_jury_count: juryCount,
  };

  if (submitBtn) {
    submitBtn.disabled = true;
    submitBtn.textContent = 'Saving Changes...';
  }

  try {
    const res = await fetch(`/api/admin/events/${eventId}`, {
      method: 'PUT',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(payload),
    });

    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      showAlert(alertEl, err.detail || `Server returned error (${res.status}).`);
      if (submitBtn) {
        submitBtn.disabled = false;
        submitBtn.textContent = 'Save Event Changes';
      }
      return;
    }

    window.location.reload();
  } catch (err) {
    showAlert(alertEl, 'Network or server error while updating event.');
    if (submitBtn) {
      submitBtn.disabled = false;
      submitBtn.textContent = 'Save Event Changes';
    }
  }
}

// =========================================================================
// 7. Inspect Event Details Modal
// =========================================================================
async function openEventDetailsModal(eventId) {
  const container = document.getElementById('event-details-content');
  if (!container) return;

  container.innerHTML = `
    <div style="text-align: center; padding: 2rem; color: var(--text-muted, #64748B);">
      <span>Loading event details...</span>
    </div>
  `;

  openModal('modal-event-details');

  try {
    const res = await fetch(`/api/admin/events/${eventId}`);
    if (!res.ok) {
      container.innerHTML = `<div class="admin-alert admin-alert-danger">Failed to load event details.</div>`;
      return;
    }
    const ev = await res.json();

    const formatDate = (isoStr) => {
      if (!isoStr) return 'N/A';
      const d = new Date(isoStr);
      return d.toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' });
    };

    const formatDateTime = (isoStr) => {
      if (!isoStr) return 'N/A';
      const d = new Date(isoStr);
      return d.toLocaleString('en-GB', { day: '2-digit', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' }) + ' IST';
    };

    const typeBadge = ev.event_type === 'ZONAL'
      ? `<span class="badge" style="background: rgba(217, 119, 6, 0.1); color: #B45309; border: 1px solid rgba(217, 119, 6, 0.25); font-weight: 700;">ZONAL</span>`
      : `<span class="badge" style="background: rgba(124, 58, 237, 0.1); color: #7C3AED; border: 1px solid rgba(124, 58, 237, 0.25); font-weight: 700;">STATE GRAND FINALE</span>`;

    const resultsBadge = ev.is_results_published
      ? `<span class="badge" style="background: rgba(16, 185, 129, 0.12); color: #059669; border: 1px solid rgba(16, 185, 129, 0.3); font-weight: 700;">PUBLISHED</span>`
      : `<span class="badge" style="background: rgba(100, 116, 139, 0.1); color: #64748B; font-weight: 600;">PENDING PUBLICATION</span>`;

    container.innerHTML = `
      <div style="display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 1.25rem;">
        <div>
          <h4 style="font-size: 1.1rem; font-weight: 800; color: var(--text-main, #0F172A); margin: 0 0 0.25rem 0;">${ev.name}</h4>
          <span style="font-size: 0.8rem; color: var(--text-muted, #64748B);">Event ID: #${ev.id} &bull; Season ID: #${ev.edition_id}</span>
        </div>
        <div>
          ${typeBadge}
        </div>
      </div>

      <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 0.75rem; margin-bottom: 1rem;">
        <div style="background: var(--bg-surface-hover, #F8FAFC); border: 1px solid var(--border-subtle, #E2E8F0); border-radius: var(--radius-sm, 8px); padding: 0.85rem;">
          <span style="display: block; font-size: 0.75rem; font-weight: 600; color: var(--text-muted, #64748B);">Competition Zone</span>
          <strong style="display: block; font-size: 0.9rem; color: var(--text-main, #0F172A); margin-top: 0.25rem;">
            ${ev.zone_name ? ev.zone_name : 'Statewide (No Zone Bound)'}
          </strong>
        </div>

        <div style="background: var(--bg-surface-hover, #F8FAFC); border: 1px solid var(--border-subtle, #E2E8F0); border-radius: var(--radius-sm, 8px); padding: 0.85rem;">
          <span style="display: block; font-size: 0.75rem; font-weight: 600; color: var(--text-muted, #64748B);">Event Date</span>
          <strong style="display: block; font-size: 0.9rem; color: var(--text-main, #0F172A); margin-top: 0.25rem;">
            ${formatDate(ev.event_date)}
          </strong>
        </div>
      </div>

      <div style="background: var(--bg-surface-hover, #F8FAFC); border: 1px solid var(--border-subtle, #E2E8F0); border-radius: var(--radius-sm, 8px); padding: 0.85rem; margin-bottom: 1rem;">
        <span style="display: block; font-size: 0.75rem; font-weight: 700; color: var(--text-muted, #64748B); margin-bottom: 0.35rem;">
          IST Registration Timeline
        </span>
        <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 0.5rem; font-size: 0.85rem;">
          <div>
            <span style="color: var(--text-muted, #64748B); font-size: 0.75rem;">Window Opens:</span><br>
            <strong style="color: var(--text-main, #0F172A);">${formatDateTime(ev.registration_opens_at)}</strong>
          </div>
          <div>
            <span style="color: var(--text-muted, #64748B); font-size: 0.75rem;">Window Closes:</span><br>
            <strong style="color: var(--text-main, #0F172A);">${formatDateTime(ev.registration_closes_at)}</strong>
          </div>
        </div>
      </div>

      <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 0.75rem;">
        <div style="background: var(--bg-surface-hover, #F8FAFC); border: 1px solid var(--border-subtle, #E2E8F0); border-radius: var(--radius-sm, 8px); padding: 0.85rem;">
          <span style="display: block; font-size: 0.75rem; font-weight: 600; color: var(--text-muted, #64748B);">Jury Quorum</span>
          <strong style="display: block; font-size: 0.9rem; color: var(--text-main, #0F172A); margin-top: 0.25rem;">
            ${ev.required_jury_count} Jurors Required
          </strong>
        </div>

        <div style="background: var(--bg-surface-hover, #F8FAFC); border: 1px solid var(--border-subtle, #E2E8F0); border-radius: var(--radius-sm, 8px); padding: 0.85rem;">
          <span style="display: block; font-size: 0.75rem; font-weight: 600; color: var(--text-muted, #64748B);">Official Results</span>
          <div style="margin-top: 0.25rem;">
            ${resultsBadge}
          </div>
        </div>
      </div>
    `;
  } catch (e) {
    container.innerHTML = `<div class="admin-alert admin-alert-danger">Error rendering event details.</div>`;
  }
}

// =========================================================================
// 8. Utility Helpers
// =========================================================================
function showAlert(el, msg) {
  if (el) {
    el.textContent = msg;
    el.style.display = 'block';
  } else {
    alert(msg);
  }
}

// Explicit window bindings for inline HTML event handlers
window.switchEventConfigTab = switchEventConfigTab;
window.filterEventsTable = filterEventsTable;
window.resetEventsFilters = resetEventsFilters;
window.openModal = openModal;
window.closeModal = closeModal;
window.autoCalculateRegistrationWindow = autoCalculateRegistrationWindow;
window.toggleEventTypeInputs = toggleEventTypeInputs;
window.openCreateEventModal = openCreateEventModal;
window.handleCreateEventSubmit = handleCreateEventSubmit;
window.openEditEventModal = openEditEventModal;
window.handleEditEventSubmit = handleEditEventSubmit;
window.openEventDetailsModal = openEventDetailsModal;

