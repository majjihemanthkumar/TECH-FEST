/**
 * POLYTECHFEST 2026–27 — SUPER ADMIN: ADMIN MANAGEMENT & ACCOUNT GOVERNANCE
 * File: app/static/js/administration/super_admin/admin_mgmt.js
 * Handles:
 * 1. Admin account creation & validation
 * 2. Status toggling (activation / deactivation) with confirmation
 * 3. Password reset with strength validation & cryptographic generator
 * 4. Client-side live search and status filtering
 * 5. Password visibility toggling
 */

let pendingStatusToggle = {
  userId: null,
  userName: '',
  targetStatus: false
};

// =========================================================================
// 1. Modal Lifecycle Handlers
// =========================================================================
function openModal(modalId) {
  const modal = document.getElementById(modalId);
  if (modal) {
    modal.classList.remove('modal-hidden');
    // Auto-focus first input if available
    const firstInput = modal.querySelector('input:not([type="hidden"]), select, textarea');
    if (firstInput) {
      setTimeout(() => firstInput.focus(), 60);
    }
  }
}

function closeModal(modalId) {
  const modal = document.getElementById(modalId);
  if (modal) {
    modal.classList.add('modal-hidden');
    // Clear any active alerts inside this modal
    const alertBox = modal.querySelector('[id$="-alert"]');
    if (alertBox) {
      alertBox.style.display = 'none';
      alertBox.textContent = '';
    }
  }
}

// Global modal dismiss listeners
document.addEventListener('keydown', function (e) {
  if (e.key === 'Escape') {
    document.querySelectorAll('.modal-overlay:not(.modal-hidden)').forEach(modal => {
      closeModal(modal.id);
    });
  }
});

document.addEventListener('click', function (e) {
  if (e.target.classList && e.target.classList.contains('modal-overlay')) {
    closeModal(e.target.id);
  }
});

// =========================================================================
// 2. Alert Notification Helpers
// =========================================================================
function showPageAlert(message, type = 'success') {
  const alertEl = document.getElementById('admin-mgmt-alert');
  if (!alertEl) return;

  const bg = type === 'success' ? '#ECFDF5' : '#FEF2F2';
  const border = type === 'success' ? '#A7F3D0' : '#FECACA';
  const text = type === 'success' ? '#065F46' : '#991B1B';

  alertEl.style.display = 'block';
  alertEl.style.background = bg;
  alertEl.style.border = `1px solid ${border}`;
  alertEl.style.color = text;
  alertEl.style.padding = '0.75rem 1rem';
  alertEl.style.borderRadius = '6px';
  alertEl.style.fontSize = '0.85rem';
  alertEl.style.fontWeight = '600';
  alertEl.innerHTML = message;

  alertEl.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  setTimeout(() => {
    alertEl.style.display = 'none';
  }, 6000);
}

function showModalAlert(modalAlertId, message, type = 'danger') {
  const alertEl = document.getElementById(modalAlertId);
  if (!alertEl) return;

  const bg = type === 'success' ? '#ECFDF5' : '#FEF2F2';
  const border = type === 'success' ? '#A7F3D0' : '#FECACA';
  const text = type === 'success' ? '#065F46' : '#991B1B';

  alertEl.style.display = 'block';
  alertEl.style.background = bg;
  alertEl.style.border = `1px solid ${border}`;
  alertEl.style.color = text;
  alertEl.innerHTML = message;
}

// =========================================================================
// 3. Password Utilities & Cryptographic Generator
// =========================================================================
function generateStrongPassword(targetInputId) {
  const chars = 'ABCDEFGHJKLMNPQRSTUVWXYZabcdefghjkmnpqrstuvwxyz23456789!@#$%^&*()_+';
  const array = new Uint8Array(14);
  window.crypto.getRandomValues(array);
  let password = '';
  for (let i = 0; i < array.length; i++) {
    password += chars[array[i] % chars.length];
  }

  const inputEl = document.getElementById(targetInputId);
  if (inputEl) {
    inputEl.value = password;
    inputEl.type = 'text'; // temporarily reveal so admin can view/copy it
    inputEl.focus();
    inputEl.select();

    // Revert to password type on blur if desired, or keep as text while viewing
    const toggleBtn = inputEl.parentElement.querySelector('.password-toggle-btn');
    if (toggleBtn) {
      toggleBtn.innerHTML = `
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19m-6.72-1.07a3 3 0 1 1-4.24-4.24"/><line x1="1" y1="1" x2="23" y2="23"/>
        </svg>
      `;
    }
  }
}

function togglePasswordVisibility(inputId, btnElement) {
  const inputEl = document.getElementById(inputId);
  if (!inputEl) return;

  if (inputEl.type === 'password') {
    inputEl.type = 'text';
    btnElement.innerHTML = `
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
        <path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19m-6.72-1.07a3 3 0 1 1-4.24-4.24"/><line x1="1" y1="1" x2="23" y2="23"/>
      </svg>
    `;
  } else {
    inputEl.type = 'password';
    btnElement.innerHTML = `
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
        <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/>
      </svg>
    `;
  }
}

// =========================================================================
// 4. Live Search and Status Filtering
// =========================================================================
function handleClientSearch(query) {
  filterAdminRows();
}

function handleStatusFilterChange(status) {
  filterAdminRows();
}

function filterAdminRows() {
  const query = (document.getElementById('admin-search-input')?.value || '').trim().toLowerCase();
  const statusFilter = (document.getElementById('admin-status-filter')?.value || 'all').toLowerCase();

  const rows = document.querySelectorAll('#admins-tbody tr[data-admin-id]');
  let visibleCount = 0;

  rows.forEach(row => {
    const name = (row.getAttribute('data-admin-name') || '').toLowerCase();
    const email = (row.getAttribute('data-admin-email') || '').toLowerCase();
    const status = (row.getAttribute('data-admin-status') || '').toLowerCase();

    const matchesSearch = !query || name.includes(query) || email.includes(query);
    const matchesStatus = statusFilter === 'all' || status === statusFilter;

    if (matchesSearch && matchesStatus) {
      row.style.display = '';
      visibleCount++;
    } else {
      row.style.display = 'none';
    }
  });

  const emptyRow = document.getElementById('admins-empty-row');
  if (emptyRow) {
    emptyRow.style.display = visibleCount === 0 ? '' : 'none';
  }

  const badge = document.getElementById('admins-count-badge');
  if (badge) {
    badge.textContent = `${visibleCount} Accounts`;
  }
}

// =========================================================================
// 5. Admin Account Creation (Provisioning)
// =========================================================================
function openCreateAdminModal() {
  const form = document.getElementById('form-create-admin');
  if (form) form.reset();
  const alertBox = document.getElementById('create-admin-alert');
  if (alertBox) alertBox.style.display = 'none';
  openModal('modal-create-admin');
}

async function handleCreateAdmin(event) {
  event.preventDefault();

  const nameInput = document.getElementById('create-admin-name');
  const emailInput = document.getElementById('create-admin-email');
  const editionSelect = document.getElementById('create-admin-edition');
  const passwordInput = document.getElementById('create-admin-password');
  const submitBtn = document.getElementById('btn-submit-create-admin');

  const fullName = nameInput.value.trim();
  const email = emailInput.value.trim().toLowerCase();
  const editionId = parseInt(editionSelect.value, 10);
  const password = passwordInput.value;

  if (!fullName || fullName.length < 2) {
    showModalAlert('create-admin-alert', 'Please enter a valid administrator full name (minimum 2 characters).');
    return;
  }

  const emailRegex = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;
  if (!email || !emailRegex.test(email)) {
    showModalAlert('create-admin-alert', 'Please enter a valid official email address format.');
    return;
  }

  if (!password || password.length < 8) {
    showModalAlert('create-admin-alert', 'Password must be at least 8 characters long.');
    return;
  }

  const payload = {
    edition_id: editionId,
    email: email,
    full_name: fullName,
    role: 'ADMIN',
    password: password
  };

  try {
    submitBtn.disabled = true;
    submitBtn.textContent = 'Provisioning...';

    const res = await fetch('/api/admin/users', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify(payload)
    });

    const data = await res.json();

    if (!res.ok) {
      const errorMsg = data.detail || 'Failed to provision admin account.';
      showModalAlert('create-admin-alert', errorMsg);
      submitBtn.disabled = false;
      submitBtn.textContent = 'Provision Admin';
      return;
    }

    closeModal('modal-create-admin');
    showPageAlert(`Administrator <strong>${data.full_name}</strong> (${data.email}) provisioned successfully.`);
    setTimeout(() => window.location.reload(), 1000);
  } catch (err) {
    showModalAlert('create-admin-alert', 'Network or server error while provisioning administrator account.');
    submitBtn.disabled = false;
    submitBtn.textContent = 'Provision Admin';
  }
}

// =========================================================================
// 6. Admin Account Details
// =========================================================================
function showAdminDetails(id, name, email, editionName, isActive, createdAt, lastLogin) {
  document.getElementById('detail-admin-id').textContent = `#${id}`;
  document.getElementById('detail-admin-name').textContent = name;
  document.getElementById('detail-admin-email').textContent = email;
  document.getElementById('detail-admin-edition').textContent = editionName;
  document.getElementById('detail-admin-created').textContent = createdAt;
  document.getElementById('detail-admin-lastlogin').textContent = lastLogin;

  const statusEl = document.getElementById('detail-admin-status');
  if (isActive) {
    statusEl.innerHTML = '<span class="badge badge-success"><span class="status-dot status-dot-active" style="width: 6px; height: 6px; background: #10B981; border-radius: 50%; display: inline-block; margin-right: 4px;"></span>Active</span>';
  } else {
    statusEl.innerHTML = '<span class="badge badge-neutral" style="color: #DC2626; background: #FEE2E2;"><span class="status-dot" style="width: 6px; height: 6px; background: #DC2626; border-radius: 50%; display: inline-block; margin-right: 4px;"></span>Suspended</span>';
  }

  openModal('modal-admin-details');
}

// =========================================================================
// 7. Password Reset
// =========================================================================
function openResetPasswordModal(id, name, email) {
  document.getElementById('reset-admin-id').value = id;
  document.getElementById('reset-admin-display-name').textContent = name;
  document.getElementById('reset-admin-display-email').textContent = email;
  const inputEl = document.getElementById('reset-password-input');
  if (inputEl) {
    inputEl.value = '';
    inputEl.type = 'password';
  }
  const alertBox = document.getElementById('reset-pwd-alert');
  if (alertBox) alertBox.style.display = 'none';

  openModal('modal-reset-password');
}

async function handleResetPassword(event) {
  event.preventDefault();

  const id = document.getElementById('reset-admin-id').value;
  const newPassword = document.getElementById('reset-password-input').value;
  const submitBtn = document.getElementById('btn-submit-reset-pwd');

  if (!newPassword || newPassword.length < 8) {
    showModalAlert('reset-pwd-alert', 'New password must be at least 8 characters long.');
    return;
  }

  try {
    submitBtn.disabled = true;
    submitBtn.textContent = 'Resetting...';

    const res = await fetch(`/api/admin/users/${id}/reset-password`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({ new_password: newPassword })
    });

    const data = await res.json();

    if (!res.ok) {
      const errorMsg = data.detail || 'Failed to reset administrator password.';
      showModalAlert('reset-pwd-alert', errorMsg);
      submitBtn.disabled = false;
      submitBtn.textContent = 'Reset Password';
      return;
    }

    closeModal('modal-reset-password');
    showPageAlert(`Authentication password for administrator ID ${id} was reset successfully. Audited security event recorded.`);
  } catch (err) {
    showModalAlert('reset-pwd-alert', 'Network error during password reset.');
    submitBtn.disabled = false;
    submitBtn.textContent = 'Reset Password';
  }
}

// =========================================================================
// 8. Account Status Toggle (Activate / Deactivate)
// =========================================================================
function confirmToggleStatus(id, name, isCurrentlyActive) {
  pendingStatusToggle = {
    userId: id,
    userName: name,
    targetStatus: !isCurrentlyActive
  };

  const titleEl = document.getElementById('confirm-status-title');
  const messageEl = document.getElementById('confirm-status-message');
  const warningEl = document.getElementById('confirm-status-warning');
  const submitBtn = document.getElementById('btn-submit-confirm-status');

  if (isCurrentlyActive) {
    titleEl.textContent = 'Suspend Administrator Account';
    messageEl.innerHTML = `Are you sure you want to suspend access for <strong>${name}</strong>?`;
    warningEl.style.display = 'block';
    submitBtn.className = 'btn btn-danger btn-sm';
    submitBtn.textContent = 'Suspend Account';
  } else {
    titleEl.textContent = 'Reactivate Administrator Account';
    messageEl.innerHTML = `Are you sure you want to reactivate access for <strong>${name}</strong>?`;
    warningEl.style.display = 'none';
    submitBtn.className = 'btn btn-success btn-sm';
    submitBtn.textContent = 'Reactivate Account';
  }

  openModal('modal-confirm-status');
}

async function executeStatusToggle() {
  const { userId, userName, targetStatus } = pendingStatusToggle;
  if (!userId) return;

  const submitBtn = document.getElementById('btn-submit-confirm-status');

  try {
    submitBtn.disabled = true;
    submitBtn.textContent = 'Updating...';

    const res = await fetch(`/api/admin/users/${userId}/status`, {
      method: 'PATCH',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({ is_active: targetStatus })
    });

    const data = await res.json();

    if (!res.ok) {
      const errorMsg = data.detail || 'Failed to update account status.';
      alert(errorMsg);
      submitBtn.disabled = false;
      return;
    }

    closeModal('modal-confirm-status');
    const actionLabel = targetStatus ? 'reactivated' : 'suspended';
    showPageAlert(`Administrator <strong>${userName}</strong> was ${actionLabel} successfully.`);
    setTimeout(() => window.location.reload(), 800);
  } catch (err) {
    alert('Network error while toggling account status.');
    submitBtn.disabled = false;
  }
}
