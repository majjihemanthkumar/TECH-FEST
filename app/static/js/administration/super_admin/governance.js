/**
 * POLY TECHFEST 2026–27 — Super Admin Governance & Approvals Controller
 * Handles DEC-017 two-person score correction approvals and audited emergency overrides.
 */

document.addEventListener('DOMContentLoaded', () => {
  // State variables for active modal actions
  let activeApproveReqId = null;
  let activeRejectReqId = null;
  let pendingEmergencyPayload = null;

  // DOM Elements
  const tabBtnCorrections = document.getElementById('tab-btn-corrections');
  const tabBtnOverrides = document.getElementById('tab-btn-overrides');
  const sectionCorrections = document.getElementById('section-corrections');
  const sectionOverrides = document.getElementById('section-overrides');

  const toastEl = document.getElementById('gov-toast-notification');
  const toastMsg = document.getElementById('gov-toast-message');

  // Modals
  const modalApprove = document.getElementById('modal-approve');
  const modalReject = document.getElementById('modal-reject');
  const modalEmergency = document.getElementById('modal-emergency');

  // KPI elements
  const kpiPendingCount = document.getElementById('kpi-pending-count');
  const kpiApprovedCount = document.getElementById('kpi-approved-count');
  const kpiRejectedCount = document.getElementById('kpi-rejected-count');
  const kpiEmergencyCount = document.getElementById('kpi-emergency-count');
  const badgePendingCount = document.getElementById('badge-pending-count');
  const pendingQueueBadge = document.getElementById('pending-queue-badge');

  // -------------------------------------------------------------------------
  // 1. Toast Notification Helper
  // -------------------------------------------------------------------------
  let toastTimer = null;
  function showToast(message, type = 'success') {
    if (toastTimer) clearTimeout(toastTimer);
    toastMsg.textContent = message;
    toastEl.className = `gov-toast show ${type}`;
    toastTimer = setTimeout(() => {
      toastEl.className = 'gov-toast';
    }, 4500);
  }

  // -------------------------------------------------------------------------
  // 2. Tab Navigation
  // -------------------------------------------------------------------------
  function switchTab(target) {
    if (target === 'section-corrections') {
      tabBtnCorrections.classList.add('active');
      tabBtnOverrides.classList.remove('active');
      sectionCorrections.style.display = 'block';
      sectionOverrides.style.display = 'none';
    } else {
      tabBtnOverrides.classList.add('active');
      tabBtnCorrections.classList.remove('active');
      sectionOverrides.style.display = 'block';
      sectionCorrections.style.display = 'none';
    }
  }

  tabBtnCorrections?.addEventListener('click', () => switchTab('section-corrections'));
  tabBtnOverrides?.addEventListener('click', () => switchTab('section-overrides'));

  // -------------------------------------------------------------------------
  // 3. Modal Lifecycle Handlers
  // -------------------------------------------------------------------------
  function openModal(modal) {
    if (!modal) return;
    modal.classList.add('open');
    document.body.style.overflow = 'hidden';
  }

  function closeModal(modal) {
    if (!modal) return;
    modal.classList.remove('open');
    document.body.style.overflow = '';
  }

  document.querySelectorAll('[data-dismiss="modal"]').forEach(btn => {
    btn.addEventListener('click', e => {
      const modal = e.target.closest('.gov-modal-backdrop');
      closeModal(modal);
    });
  });

  window.addEventListener('click', e => {
    if (e.target.classList.contains('gov-modal-backdrop')) {
      closeModal(e.target);
    }
  });

  window.addEventListener('keydown', e => {
    if (e.key === 'Escape') {
      document.querySelectorAll('.gov-modal-backdrop.open').forEach(m => closeModal(m));
    }
  });

  // -------------------------------------------------------------------------
  // 4. DEC-017 Score Correction Approval
  // -------------------------------------------------------------------------
  document.addEventListener('click', e => {
    const btnApprove = e.target.closest('.btn-approve-action');
    if (!btnApprove) return;

    const reqId = btnApprove.dataset.reqId;
    const row = document.getElementById(`req-row-${reqId}`);
    if (!row) return;

    if (row.dataset.isOwn === 'true') {
      showToast('DEC-017 Two-Person Invariant: Requesters cannot approve their own score corrections.', 'error');
      return;
    }

    activeApproveReqId = reqId;
    document.getElementById('modal-appr-req-id').textContent = `#${reqId}`;
    document.getElementById('modal-appr-project').textContent = row.dataset.project;
    document.getElementById('modal-appr-criterion').textContent = row.dataset.criterion;
    document.getElementById('modal-appr-score-shift').innerHTML = `
      <span style="text-decoration: line-through; color: #64748B;">${parseFloat(row.dataset.old).toFixed(2)}</span>
      &rarr;
      <strong>${parseFloat(row.dataset.new).toFixed(2)}</strong>
      <span style="color: ${row.dataset.diff.startsWith('+') ? '#16A34A' : '#DC2626'}; font-weight: 700;">(${row.dataset.diff})</span>
    `;
    document.getElementById('modal-appr-reason').textContent = `“${row.dataset.reason}”`;

    openModal(modalApprove);
  });

  const btnConfirmApprove = document.getElementById('btn-confirm-approve');
  btnConfirmApprove?.addEventListener('click', async () => {
    if (!activeApproveReqId) return;

    btnConfirmApprove.disabled = true;
    btnConfirmApprove.textContent = 'Authorizing...';

    try {
      const res = await fetch(`/api/evaluations/corrections/requests/${activeApproveReqId}/approve`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
      });

      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || 'Authorization failed.');
      }

      showToast(`Score correction #${activeApproveReqId} authorized and recorded under DEC-017.`, 'success');
      closeModal(modalApprove);

      // Remove from pending table
      const row = document.getElementById(`req-row-${activeApproveReqId}`);
      if (row) {
        // Prepend to resolved table
        prependResolvedRow({
          id: activeApproveReqId,
          project_title: row.dataset.project,
          criterion_name: row.dataset.criterion,
          old_score: parseFloat(row.dataset.old).toFixed(2),
          new_score: parseFloat(row.dataset.new).toFixed(2),
          status: 'APPROVED',
          reason: row.dataset.reason,
        });

        row.remove();
      }

      updatePendingCounts();
      const currentApproved = parseInt(kpiApprovedCount.textContent) || 0;
      kpiApprovedCount.textContent = currentApproved + 1;
    } catch (err) {
      showToast(err.message, 'error');
    } finally {
      btnConfirmApprove.disabled = false;
      btnConfirmApprove.textContent = 'Confirm & Authorize';
      activeApproveReqId = null;
    }
  });

  // -------------------------------------------------------------------------
  // 5. DEC-017 Score Correction Rejection
  // -------------------------------------------------------------------------
  document.addEventListener('click', e => {
    const btnReject = e.target.closest('.btn-reject-action');
    if (!btnReject) return;

    const reqId = btnReject.dataset.reqId;
    const row = document.getElementById(`req-row-${reqId}`);
    if (!row) return;

    activeRejectReqId = reqId;
    document.getElementById('modal-rej-project').textContent = row.dataset.project;
    document.getElementById('modal-rej-criterion').textContent = row.dataset.criterion;
    document.getElementById('modal-rej-reason').value = '';
    document.getElementById('modal-rej-error').style.display = 'none';

    openModal(modalReject);
  });

  const btnConfirmReject = document.getElementById('btn-confirm-reject');
  btnConfirmReject?.addEventListener('click', async () => {
    if (!activeRejectReqId) return;

    const reasonInput = document.getElementById('modal-rej-reason');
    const reasonText = reasonInput.value.trim();

    if (!reasonText || reasonText.length < 3) {
      document.getElementById('modal-rej-error').style.display = 'block';
      reasonInput.focus();
      return;
    }
    document.getElementById('modal-rej-error').style.display = 'none';

    btnConfirmReject.disabled = true;
    btnConfirmReject.textContent = 'Rejecting...';

    try {
      const url = `/api/evaluations/corrections/requests/${activeRejectReqId}/reject?rejection_reason=${encodeURIComponent(reasonText)}`;
      const res = await fetch(url, {
        method: 'POST',
        credentials: 'include',
      });

      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || 'Rejection failed.');
      }

      showToast(`Score correction #${activeRejectReqId} rejected with logged rationale.`, 'success');
      closeModal(modalReject);

      // Remove from pending table
      const row = document.getElementById(`req-row-${activeRejectReqId}`);
      if (row) {
        prependResolvedRow({
          id: activeRejectReqId,
          project_title: row.dataset.project,
          criterion_name: row.dataset.criterion,
          old_score: parseFloat(row.dataset.old).toFixed(2),
          new_score: parseFloat(row.dataset.new).toFixed(2),
          status: 'REJECTED',
          reason: reasonText,
        });

        row.remove();
      }

      updatePendingCounts();
      const currentRejected = parseInt(kpiRejectedCount.textContent) || 0;
      kpiRejectedCount.textContent = currentRejected + 1;
    } catch (err) {
      showToast(err.message, 'error');
    } finally {
      btnConfirmReject.disabled = false;
      btnConfirmReject.textContent = 'Confirm Rejection';
      activeRejectReqId = null;
    }
  });

  function updatePendingCounts() {
    const tbody = document.getElementById('pending-requests-tbody');
    const remainingRows = tbody.querySelectorAll('tr[id^="req-row-"]').length;

    kpiPendingCount.textContent = remainingRows;
    badgePendingCount.textContent = remainingRows;
    pendingQueueBadge.textContent = `${remainingRows} Pending`;

    if (remainingRows === 0) {
      tbody.innerHTML = `
        <tr id="pending-empty-row">
          <td colspan="7">
            <div class="gov-empty-state">
              <svg class="gov-empty-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><circle cx="12" cy="12" r="10"></circle><polyline points="12 6 12 12 16 14"></polyline></svg>
              <div style="font-weight: 600; color: #0F172A; margin-bottom: 0.25rem;">No Pending Correction Requests</div>
              <div style="font-size: 0.85rem;">All score correction submissions have been processed and resolved.</div>
            </div>
          </td>
        </tr>
      `;
    }
  }

  function prependResolvedRow(item) {
    const tbody = document.getElementById('resolved-history-tbody');
    const nowIst = new Date().toLocaleString('en-US', { timeZone: 'Asia/Kolkata', hour12: true });

    const badgeClass = item.status === 'APPROVED' ? 'badge-success' : 'badge-danger';
    const tr = document.createElement('tr');
    tr.innerHTML = `
      <td><span class="badge badge-neutral" style="font-family: monospace;">#${item.id}</span></td>
      <td style="font-size: 0.8rem; color: #64748B; white-space: nowrap;">Just now (${nowIst})</td>
      <td>
        <div style="font-weight: 600; color: #0F172A;">${escapeHtml(item.project_title)}</div>
        <div style="font-size: 0.75rem; color: #64748B;">${escapeHtml(item.criterion_name)}</div>
      </td>
      <td>
        <div class="score-compare-box">
          <span class="score-old">${item.old_score}</span>
          <span class="score-arrow">&rarr;</span>
          <span class="score-new">${item.new_score}</span>
        </div>
      </td>
      <td><span class="badge ${badgeClass}">${item.status === 'APPROVED' ? 'Approved' : 'Rejected'}</span></td>
      <td><div style="font-weight: 500;">Authorized Super Admin</div></td>
      <td><div style="font-weight: 500;">Super Admin</div></td>
      <td style="font-size: 0.8rem; color: #475569;">${escapeHtml(item.reason)}</td>
    `;

    // Remove empty placeholder row if exists
    const emptyRow = tbody.querySelector('td[colspan="8"]');
    if (emptyRow) {
      emptyRow.closest('tr').remove();
    }

    tbody.insertBefore(tr, tbody.firstChild);
  }

  // -------------------------------------------------------------------------
  // 6. Emergency System Override Desk
  // -------------------------------------------------------------------------
  const projectSelect = document.getElementById('override-project-select');
  const currentStatusBadge = document.getElementById('current-status-badge');
  const targetStatusSelect = document.getElementById('override-target-status');
  const justificationInput = document.getElementById('override-justification');
  const charCounter = document.getElementById('char-counter');
  const overrideForm = document.getElementById('emergency-override-form');

  projectSelect?.addEventListener('change', () => {
    const selectedOpt = projectSelect.selectedOptions[0];
    if (!selectedOpt || !selectedOpt.value) {
      currentStatusBadge.innerHTML = 'No project selected';
      currentStatusBadge.style.color = '#475569';
      return;
    }
    const status = selectedOpt.dataset.status || 'Unknown';
    currentStatusBadge.innerHTML = `<span class="badge badge-neutral">${escapeHtml(status)}</span>`;
  });

  justificationInput?.addEventListener('input', () => {
    const len = justificationInput.value.length;
    charCounter.textContent = len;
    if (len < 10) {
      charCounter.style.color = '#DC2626';
      charCounter.style.fontWeight = '700';
    } else {
      charCounter.style.color = '#16A34A';
      charCounter.style.fontWeight = '600';
    }
  });

  overrideForm?.addEventListener('submit', e => {
    e.preventDefault();

    const selectedOpt = projectSelect.selectedOptions[0];
    const projectId = selectedOpt ? selectedOpt.value : null;
    const projectTitle = selectedOpt ? selectedOpt.dataset.title : '';
    const oldStatus = selectedOpt ? selectedOpt.dataset.status : '';
    const newStatus = targetStatusSelect.value;
    const reason = justificationInput.value.trim();

    if (!projectId) {
      showToast('Please select a project to override.', 'error');
      projectSelect.focus();
      return;
    }
    if (!newStatus) {
      showToast('Please select a target lifecycle status.', 'error');
      targetStatusSelect.focus();
      return;
    }
    if (reason.length < 10) {
      showToast('Justification must be at least 10 characters long.', 'error');
      justificationInput.focus();
      return;
    }

    pendingEmergencyPayload = {
      project_id: parseInt(projectId, 10),
      project_title: projectTitle,
      old_status: oldStatus,
      new_status: newStatus,
      reason: reason,
    };

    document.getElementById('modal-em-project').textContent = `#${projectId} - ${projectTitle}`;
    document.getElementById('modal-em-old-status').textContent = oldStatus;
    document.getElementById('modal-em-new-status').textContent = newStatus;
    document.getElementById('modal-em-reason').textContent = `“${reason}”`;

    openModal(modalEmergency);
  });

  const btnConfirmOverride = document.getElementById('btn-confirm-override');
  btnConfirmOverride?.addEventListener('click', async () => {
    if (!pendingEmergencyPayload) return;

    btnConfirmOverride.disabled = true;
    btnConfirmOverride.textContent = 'Executing Override...';

    try {
      const res = await fetch('/api/admin/emergency/project-state-override', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify({
          project_id: pendingEmergencyPayload.project_id,
          new_status: pendingEmergencyPayload.new_status,
          reason: pendingEmergencyPayload.reason,
        }),
      });

      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || 'Emergency override failed.');
      }

      showToast(`Emergency override executed: Project #${data.project_id} transitioned to "${data.new_status}".`, 'success');
      closeModal(modalEmergency);

      // Update project option data attribute
      const opt = projectSelect.querySelector(`option[value="${data.project_id}"]`);
      if (opt) {
        opt.dataset.status = data.new_status;
        opt.textContent = `#${data.project_id} - ${pendingEmergencyPayload.project_title} (Current: ${data.new_status})`;
      }
      currentStatusBadge.innerHTML = `<span class="badge badge-neutral">${escapeHtml(data.new_status)}</span>`;

      // Prepend to emergency history table
      prependEmergencyHistoryRow({
        project_id: data.project_id,
        project_title: pendingEmergencyPayload.project_title,
        old_status: data.old_status,
        new_status: data.new_status,
        justification: data.reason,
        actor_email: data.intervened_by,
      });

      // Update KPI
      const currentEm = parseInt(kpiEmergencyCount.textContent) || 0;
      kpiEmergencyCount.textContent = currentEm + 1;

      // Reset form fields
      overrideForm.reset();
      charCounter.textContent = '0';
      charCounter.style.color = '#64748B';
    } catch (err) {
      showToast(err.message, 'error');
    } finally {
      btnConfirmOverride.disabled = false;
      btnConfirmOverride.textContent = 'Authorize Emergency Override';
      pendingEmergencyPayload = null;
    }
  });

  function prependEmergencyHistoryRow(item) {
    const tbody = document.getElementById('emergency-history-tbody');
    const nowIst = new Date().toLocaleString('en-US', { timeZone: 'Asia/Kolkata', hour12: true });

    const tr = document.createElement('tr');
    tr.innerHTML = `
      <td style="font-size: 0.8rem; color: #64748B; white-space: nowrap;">Just now (${nowIst})</td>
      <td>
        <div style="font-weight: 600; color: #0F172A;">${escapeHtml(item.project_title)}</div>
        <div style="font-size: 0.75rem; color: #64748B;">ID: #${item.project_id}</div>
      </td>
      <td>
        <div style="display: inline-flex; align-items: center; gap: 0.35rem; font-size: 0.8rem;">
          <span class="badge badge-neutral">${escapeHtml(item.old_status)}</span>
          <span style="color: #94A3B8;">&rarr;</span>
          <span class="badge badge-danger">${escapeHtml(item.new_status)}</span>
        </div>
      </td>
      <td>
        <div style="font-weight: 600; font-size: 0.85rem;">Super Admin</div>
        <div style="font-size: 0.75rem; color: #64748B;">${escapeHtml(item.actor_email)}</div>
      </td>
      <td>
        <div style="font-size: 0.825rem; color: #334155; max-width: 250px; word-break: break-word;">
          &ldquo;${escapeHtml(item.justification)}&rdquo;
        </div>
      </td>
      <td style="font-family: monospace; font-size: 0.75rem; color: #64748B;">—</td>
    `;

    const emptyRow = document.getElementById('emergency-empty-row');
    if (emptyRow) emptyRow.remove();

    tbody.insertBefore(tr, tbody.firstChild);

    const countBadge = document.getElementById('emergency-history-count');
    if (countBadge) {
      const rows = tbody.querySelectorAll('tr').length;
      countBadge.textContent = `${rows} Audited Overrides`;
    }
  }

  function escapeHtml(text) {
    if (!text) return '';
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
  }
});
