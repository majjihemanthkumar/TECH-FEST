/**
 * POLY TECHFEST 2026–27 — SUPER ADMIN
 * Master Data Management Controller (Phase 5)
 * Handles tab navigation, district-zone allocations, departments, and institutions.
 */

document.addEventListener('DOMContentLoaded', function () {
  // Modal backdrop click listener
  document.querySelectorAll('.modal-overlay').forEach(function (overlay) {
    overlay.addEventListener('click', function (e) {
      if (e.target === overlay) {
        closeModal(overlay.id);
      }
    });
  });

  // Modal Escape key listener
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') {
      document.querySelectorAll('.modal-overlay:not(.modal-hidden)').forEach(function (modal) {
        closeModal(modal.id);
      });
    }
  });

  // Read section from query parameter or URL hash
  const urlParams = new URLSearchParams(window.location.search);
  const sectionParam = urlParams.get('section');
  const hashParam = window.location.hash ? window.location.hash.replace('#', '') : null;
  const initialSection = sectionParam || hashParam || 'districts';

  if (['districts', 'zones', 'departments', 'institutions'].includes(initialSection)) {
    switchMasterDataTab(initialSection, false);
  }
});

/**
 * Switch Master Data ordered tabs (Districts -> Zones -> Departments -> Institutions)
 */
function switchMasterDataTab(sectionName, updateUrl = true) {
  const validSections = ['districts', 'zones', 'departments', 'institutions'];
  if (!validSections.includes(sectionName)) return;

  // Update tab buttons
  validSections.forEach(function (sec) {
    const btn = document.getElementById(`tab-btn-${sec}`);
    const sectionEl = document.getElementById(`section-${sec}`);
    if (btn) {
      if (sec === sectionName) {
        btn.classList.add('active');
        btn.setAttribute('aria-selected', 'true');
      } else {
        btn.classList.remove('active');
        btn.setAttribute('aria-selected', 'false');
      }
    }
    if (sectionEl) {
      if (sec === sectionName) {
        sectionEl.classList.remove('section-hidden');
      } else {
        sectionEl.classList.add('section-hidden');
      }
    }
  });

  if (updateUrl) {
    const url = new URL(window.location);
    url.searchParams.set('section', sectionName);
    window.history.replaceState({}, '', url);
  }
}

/**
 * Open Modal helper
 */
function openModal(modalId) {
  const modal = document.getElementById(modalId);
  if (!modal) return;
  modal.classList.remove('modal-hidden');
  modal.classList.remove('is-hidden');
  modal.setAttribute('aria-hidden', 'false');
  document.body.style.overflow = 'hidden';

  const firstInput = modal.querySelector('input:not([type=hidden]), select, textarea, button:not(.modal-close-btn)');
  if (firstInput) {
    setTimeout(() => firstInput.focus(), 80);
  }
}

/**
 * Close Modal helper
 */
function closeModal(modalId) {
  const modal = document.getElementById(modalId);
  if (!modal) return;
  modal.classList.add('modal-hidden');
  modal.setAttribute('aria-hidden', 'true');
  document.body.style.overflow = '';

  const alertBox = modal.querySelector('[id$="-alert"]');
  if (alertBox) {
    alertBox.style.display = 'none';
    alertBox.textContent = '';
  }
}

/**
 * Show notification banner alert on Master Data page
 */
function showMasterDataAlert(message, isSuccess) {
  const alertBox = document.getElementById('master-data-page-alert');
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

// ============================================================================
// 1. DISTRICTS SECTION CONTROLLER
// ============================================================================

function openCreateDistrictModal() {
  const form = document.getElementById('form-create-district');
  if (form) form.reset();
  const alertBox = document.getElementById('create-district-alert');
  if (alertBox) alertBox.style.display = 'none';
  openModal('modal-create-district');
}

async function handleCreateDistrict(event) {
  event.preventDefault();
  const nameInput = document.getElementById('create-dist-name');
  const zoneSelect = document.getElementById('create-dist-zone');
  const alertBox = document.getElementById('create-district-alert');
  const submitBtn = document.getElementById('btn-submit-create-dist');

  const payload = {
    name: (nameInput.value || '').trim(),
    zone_id: zoneSelect.value ? parseInt(zoneSelect.value, 10) : null,
    state: 'Andhra Pradesh',
  };

  submitBtn.disabled = true;
  submitBtn.textContent = 'Adding...';

  try {
    const res = await fetch('/api/admin/districts', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'Accept': 'application/json' },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) {
      alertBox.style.display = 'block';
      alertBox.style.background = '#FEF2F2';
      alertBox.style.color = '#B91C1C';
      alertBox.textContent = data.detail || 'Failed to create district.';
      submitBtn.disabled = false;
      submitBtn.textContent = 'Add District';
      return;
    }
    closeModal('modal-create-district');
    showMasterDataAlert(`District "${data.name}" added successfully.`, true);
    setTimeout(() => window.location.reload(), 600);
  } catch (err) {
    alertBox.style.display = 'block';
    alertBox.style.background = '#FEF2F2';
    alertBox.style.color = '#B91C1C';
    alertBox.textContent = 'Network error while adding district.';
    submitBtn.disabled = false;
    submitBtn.textContent = 'Add District';
  }
}

function openEditDistrictModal(id, name, state, isActive, zoneId) {
  document.getElementById('edit-dist-id').value = id;
  document.getElementById('edit-dist-name').value = name || '';
  const alertBox = document.getElementById('edit-district-alert');
  if (alertBox) alertBox.style.display = 'none';
  openModal('modal-edit-district');
}

async function handleEditDistrict(event) {
  event.preventDefault();
  const id = document.getElementById('edit-dist-id').value;
  const nameInput = document.getElementById('edit-dist-name');
  const alertBox = document.getElementById('edit-district-alert');
  const submitBtn = document.getElementById('btn-submit-edit-dist');

  const payload = {
    name: (nameInput.value || '').trim(),
  };

  submitBtn.disabled = true;
  submitBtn.textContent = 'Saving...';

  try {
    const res = await fetch(`/api/admin/districts/${id}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json', 'Accept': 'application/json' },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) {
      alertBox.style.display = 'block';
      alertBox.style.background = '#FEF2F2';
      alertBox.style.color = '#B91C1C';
      alertBox.textContent = data.detail || 'Failed to update district.';
      submitBtn.disabled = false;
      submitBtn.textContent = 'Save Changes';
      return;
    }
    closeModal('modal-edit-district');
    showMasterDataAlert(`District updated successfully to "${data.name}".`, true);
    setTimeout(() => window.location.reload(), 600);
  } catch (err) {
    alertBox.style.display = 'block';
    alertBox.style.background = '#FEF2F2';
    alertBox.style.color = '#B91C1C';
    alertBox.textContent = 'Network error while updating district.';
    submitBtn.disabled = false;
    submitBtn.textContent = 'Save Changes';
  }
}

function openReassignDistrictModal(id, name, currentZoneId, currentZoneCode) {
  document.getElementById('reassign-dist-id').value = id;
  document.getElementById('reassign-dist-name').textContent = name;
  document.getElementById('reassign-current-zone').textContent = currentZoneCode || 'Unallocated';
  document.getElementById('reassign-new-zone').value = '';
  document.getElementById('reassign-reason').value = '';
  const alertBox = document.getElementById('reassign-district-alert');
  if (alertBox) alertBox.style.display = 'none';
  openModal('modal-reassign-district');
}

async function handleReassignDistrict(event) {
  event.preventDefault();
  const id = document.getElementById('reassign-dist-id').value;
  const newZoneSelect = document.getElementById('reassign-new-zone');
  const reasonTextarea = document.getElementById('reassign-reason');
  const alertBox = document.getElementById('reassign-district-alert');
  const submitBtn = document.getElementById('btn-submit-reassign-dist');

  const newZoneId = parseInt(newZoneSelect.value, 10);
  const reason = (reasonTextarea.value || '').trim();

  if (!newZoneId) {
    alertBox.style.display = 'block';
    alertBox.style.background = '#FEF2F2';
    alertBox.style.color = '#B91C1C';
    alertBox.textContent = 'Please select a new competition zone.';
    return;
  }

  if (reason.length < 10) {
    alertBox.style.display = 'block';
    alertBox.style.background = '#FEF2F2';
    alertBox.style.color = '#B91C1C';
    alertBox.textContent = 'Audit justification must be at least 10 characters.';
    return;
  }

  submitBtn.disabled = true;
  submitBtn.textContent = 'Reassigning...';

  // Get current viewing edition id if any
  const urlParams = new URLSearchParams(window.location.search);
  const edId = urlParams.get('edition_id');
  const reassignUrl = edId ? `/api/admin/districts/${id}/reassign?edition_id=${edId}` : `/api/admin/districts/${id}/reassign`;

  try {
    const res = await fetch(reassignUrl, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'Accept': 'application/json' },
      body: JSON.stringify({
        new_zone_id: newZoneId,
        reason: reason,
      }),
    });
    const data = await res.json();
    if (!res.ok) {
      alertBox.style.display = 'block';
      alertBox.style.background = '#FEF2F2';
      alertBox.style.color = '#B91C1C';
      alertBox.textContent = data.detail || 'Failed to reassign district zone.';
      submitBtn.disabled = false;
      submitBtn.textContent = 'Reassign Zone';
      return;
    }
    closeModal('modal-reassign-district');
    showMasterDataAlert(`District "${data.name}" reassigned to zone successfully with audit reference.`, true);
    setTimeout(() => window.location.reload(), 600);
  } catch (err) {
    alertBox.style.display = 'block';
    alertBox.style.background = '#FEF2F2';
    alertBox.style.color = '#B91C1C';
    alertBox.textContent = 'Network error during district reassignment.';
    submitBtn.disabled = false;
    submitBtn.textContent = 'Reassign Zone';
  }
}

async function toggleDistrictStatus(id, newStatus) {
  const confirmMsg = newStatus
    ? 'Are you sure you want to activate this district?'
    : 'Are you sure you want to disable this district? Polytechnics in this district may be deactivated.';
  if (!confirm(confirmMsg)) return;

  try {
    const res = await fetch(`/api/admin/districts/${id}/status`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json', 'Accept': 'application/json' },
      body: JSON.stringify({ is_active: newStatus }),
    });
    const data = await res.json();
    if (!res.ok) {
      alert(data.detail || 'Failed to update district status.');
      return;
    }
    showMasterDataAlert(`District status updated successfully.`, true);
    setTimeout(() => window.location.reload(), 600);
  } catch (err) {
    alert('Network error while updating district status.');
  }
}

// ============================================================================
// 3. DEPARTMENTS SECTION CONTROLLER
// ============================================================================

function filterDepartmentsByInstitution(instId) {
  const rows = document.querySelectorAll('#table-departments tbody tr');
  rows.forEach(function (row) {
    if (!instId || row.getAttribute('data-inst-id') === String(instId)) {
      row.style.display = '';
    } else {
      row.style.display = 'none';
    }
  });
}

function openCreateDepartmentModal() {
  const form = document.getElementById('form-create-department');
  if (form) form.reset();
  const alertBox = document.getElementById('create-dept-alert');
  if (alertBox) alertBox.style.display = 'none';
  openModal('modal-create-department');
}

async function handleCreateDepartment(event) {
  event.preventDefault();
  const instSelect = document.getElementById('create-dept-inst');
  const codeInput = document.getElementById('create-dept-code');
  const nameInput = document.getElementById('create-dept-name');
  const alertBox = document.getElementById('create-dept-alert');
  const submitBtn = document.getElementById('btn-submit-create-dept');

  const payload = {
    institution_id: parseInt(instSelect.value, 10),
    code: (codeInput.value || '').trim().toUpperCase(),
    name: (nameInput.value || '').trim(),
  };

  submitBtn.disabled = true;
  submitBtn.textContent = 'Adding...';

  try {
    const res = await fetch('/api/admin/departments', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'Accept': 'application/json' },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) {
      alertBox.style.display = 'block';
      alertBox.style.background = '#FEF2F2';
      alertBox.style.color = '#B91C1C';
      alertBox.textContent = data.detail || 'Failed to add department branch.';
      submitBtn.disabled = false;
      submitBtn.textContent = 'Add Branch';
      return;
    }
    closeModal('modal-create-department');
    showMasterDataAlert(`Branch "${data.name}" (${data.code}) created successfully.`, true);
    setTimeout(() => {
      window.location.search = '?section=departments';
    }, 600);
  } catch (err) {
    alertBox.style.display = 'block';
    alertBox.style.background = '#FEF2F2';
    alertBox.style.color = '#B91C1C';
    alertBox.textContent = 'Network error while creating department.';
    submitBtn.disabled = false;
    submitBtn.textContent = 'Add Branch';
  }
}

function openEditDepartmentModal(id, code, name, instId) {
  document.getElementById('edit-dept-id').value = id;
  document.getElementById('edit-dept-inst-id').value = instId;
  document.getElementById('edit-dept-code').value = code || '';
  document.getElementById('edit-dept-name').value = name || '';
  const alertBox = document.getElementById('edit-dept-alert');
  if (alertBox) alertBox.style.display = 'none';
  openModal('modal-edit-department');
}

async function handleEditDepartment(event) {
  event.preventDefault();
  const id = document.getElementById('edit-dept-id').value;
  const codeInput = document.getElementById('edit-dept-code');
  const nameInput = document.getElementById('edit-dept-name');
  const alertBox = document.getElementById('edit-dept-alert');
  const submitBtn = document.getElementById('btn-submit-edit-dept');

  const payload = {
    code: (codeInput.value || '').trim().toUpperCase(),
    name: (nameInput.value || '').trim(),
  };

  submitBtn.disabled = true;
  submitBtn.textContent = 'Saving...';

  try {
    const res = await fetch(`/api/admin/departments/${id}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json', 'Accept': 'application/json' },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) {
      alertBox.style.display = 'block';
      alertBox.style.background = '#FEF2F2';
      alertBox.style.color = '#B91C1C';
      alertBox.textContent = data.detail || 'Failed to update department branch.';
      submitBtn.disabled = false;
      submitBtn.textContent = 'Save Changes';
      return;
    }
    closeModal('modal-edit-department');
    showMasterDataAlert(`Department updated to "${data.name}".`, true);
    setTimeout(() => {
      window.location.search = '?section=departments';
    }, 600);
  } catch (err) {
    alertBox.style.display = 'block';
    alertBox.style.background = '#FEF2F2';
    alertBox.style.color = '#B91C1C';
    alertBox.textContent = 'Network error while updating department.';
    submitBtn.disabled = false;
    submitBtn.textContent = 'Save Changes';
  }
}

async function toggleDepartmentStatus(id, newStatus) {
  if (!confirm(`Are you sure you want to ${newStatus ? 'enable' : 'disable'} this department?`)) return;

  try {
    const res = await fetch(`/api/admin/departments/${id}/status`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json', 'Accept': 'application/json' },
      body: JSON.stringify({ is_active: newStatus }),
    });
    const data = await res.json();
    if (!res.ok) {
      alert(data.detail || 'Failed to update department status.');
      return;
    }
    showMasterDataAlert(`Department branch status updated.`, true);
    setTimeout(() => {
      window.location.search = '?section=departments';
    }, 600);
  } catch (err) {
    alert('Network error while updating department status.');
  }
}

async function deleteDepartment(id, name) {
  if (!confirm(`Are you sure you want to delete branch "${name}"? This action cannot be undone.`)) return;

  try {
    const res = await fetch(`/api/admin/departments/${id}`, {
      method: 'DELETE',
      headers: { 'Accept': 'application/json' },
    });
    const data = await res.json();
    if (!res.ok) {
      alert(data.detail || 'Cannot delete department branch with associated project proposals.');
      return;
    }
    showMasterDataAlert(`Department branch "${name}" deleted successfully.`, true);
    setTimeout(() => {
      window.location.search = '?section=departments';
    }, 600);
  } catch (err) {
    alert('Network error while deleting department.');
  }
}

// ============================================================================
// 4. INSTITUTIONS SECTION CONTROLLER
// ============================================================================

function openCreateInstitutionModal() {
  const form = document.getElementById('form-create-institution');
  if (form) form.reset();
  const alertBox = document.getElementById('create-inst-alert');
  if (alertBox) alertBox.style.display = 'none';
  openModal('modal-create-institution');
}

async function handleCreateInstitution(event) {
  event.preventDefault();
  const codeInput = document.getElementById('create-inst-code');
  const nameInput = document.getElementById('create-inst-name');
  const distSelect = document.getElementById('create-inst-dist');
  const addressInput = document.getElementById('create-inst-address');
  const alertBox = document.getElementById('create-inst-alert');
  const submitBtn = document.getElementById('btn-submit-create-inst');

  const payload = {
    code: (codeInput.value || '').trim().toUpperCase(),
    name: (nameInput.value || '').trim(),
    district_id: parseInt(distSelect.value, 10),
    address: (addressInput.value || '').trim(),
    is_active: true,
  };

  submitBtn.disabled = true;
  submitBtn.textContent = 'Registering...';

  try {
    const res = await fetch('/api/admin/institutions', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'Accept': 'application/json' },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) {
      alertBox.style.display = 'block';
      alertBox.style.background = '#FEF2F2';
      alertBox.style.color = '#B91C1C';
      alertBox.textContent = data.detail || 'Failed to register polytechnic.';
      submitBtn.disabled = false;
      submitBtn.textContent = 'Register College';
      return;
    }
    closeModal('modal-create-institution');
    showMasterDataAlert(`Polytechnic "${data.name}" (${data.code}) registered successfully.`, true);
    setTimeout(() => {
      window.location.search = '?section=institutions';
    }, 600);
  } catch (err) {
    alertBox.style.display = 'block';
    alertBox.style.background = '#FEF2F2';
    alertBox.style.color = '#B91C1C';
    alertBox.textContent = 'Network error while registering polytechnic.';
    submitBtn.disabled = false;
    submitBtn.textContent = 'Register College';
  }
}

function openEditInstitutionModal(id, code, name, districtId, address) {
  document.getElementById('edit-inst-id').value = id;
  document.getElementById('edit-inst-code').value = code || '';
  document.getElementById('edit-inst-name').value = name || '';
  document.getElementById('edit-inst-dist').value = districtId;
  document.getElementById('edit-inst-address').value = (address && address !== 'Address not specified') ? address : '';
  const alertBox = document.getElementById('edit-inst-alert');
  if (alertBox) alertBox.style.display = 'none';
  openModal('modal-edit-institution');
}

async function handleEditInstitution(event) {
  event.preventDefault();
  const id = document.getElementById('edit-inst-id').value;
  const codeInput = document.getElementById('edit-inst-code');
  const nameInput = document.getElementById('edit-inst-name');
  const distSelect = document.getElementById('edit-inst-dist');
  const addressInput = document.getElementById('edit-inst-address');
  const alertBox = document.getElementById('edit-inst-alert');
  const submitBtn = document.getElementById('btn-submit-edit-inst');

  const payload = {
    code: (codeInput.value || '').trim().toUpperCase(),
    name: (nameInput.value || '').trim(),
    district_id: parseInt(distSelect.value, 10),
    address: (addressInput.value || '').trim(),
  };

  submitBtn.disabled = true;
  submitBtn.textContent = 'Saving...';

  try {
    const res = await fetch(`/api/admin/institutions/${id}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json', 'Accept': 'application/json' },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) {
      alertBox.style.display = 'block';
      alertBox.style.background = '#FEF2F2';
      alertBox.style.color = '#B91C1C';
      alertBox.textContent = data.detail || 'Failed to update institution.';
      submitBtn.disabled = false;
      submitBtn.textContent = 'Save Changes';
      return;
    }
    closeModal('modal-edit-institution');
    showMasterDataAlert(`Institution updated successfully to "${data.name}".`, true);
    setTimeout(() => {
      window.location.search = '?section=institutions';
    }, 600);
  } catch (err) {
    alertBox.style.display = 'block';
    alertBox.style.background = '#FEF2F2';
    alertBox.style.color = '#B91C1C';
    alertBox.textContent = 'Network error while updating institution.';
    submitBtn.disabled = false;
    submitBtn.textContent = 'Save Changes';
  }
}

function openInstitutionContactsModal(id, name, principalName, principalDesig, email, phone, address) {
  document.getElementById('contacts-inst-id').value = id;
  document.getElementById('contacts-inst-title').textContent = name;
  document.getElementById('contacts-principal-name').value = (principalName && principalName !== 'N/A') ? principalName : '';
  document.getElementById('contacts-principal-desig').value = principalDesig || 'Principal';
  document.getElementById('contacts-email').value = (email && email !== 'N/A') ? email : '';
  document.getElementById('contacts-phone').value = (phone && phone !== 'N/A') ? phone : '';
  const alertBox = document.getElementById('contacts-inst-alert');
  if (alertBox) alertBox.style.display = 'none';
  openModal('modal-institution-contacts');
}

async function handleInstitutionContacts(event) {
  event.preventDefault();
  const id = document.getElementById('contacts-inst-id').value;
  const principalName = document.getElementById('contacts-principal-name').value;
  const principalDesig = document.getElementById('contacts-principal-desig').value;
  const email = document.getElementById('contacts-email').value;
  const phone = document.getElementById('contacts-phone').value;
  const alertBox = document.getElementById('contacts-inst-alert');
  const submitBtn = document.getElementById('btn-submit-contacts-inst');

  const payload = {
    principal_name: (principalName || '').trim(),
    principal_designation: (principalDesig || 'Principal').trim(),
    contact_email: (email || '').trim(),
    contact_phone: (phone || '').trim(),
  };

  submitBtn.disabled = true;
  submitBtn.textContent = 'Updating...';

  try {
    const res = await fetch(`/api/admin/institutions/${id}/contacts`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json', 'Accept': 'application/json' },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) {
      alertBox.style.display = 'block';
      alertBox.style.background = '#FEF2F2';
      alertBox.style.color = '#B91C1C';
      alertBox.textContent = data.detail || 'Failed to update contacts.';
      submitBtn.disabled = false;
      submitBtn.textContent = 'Update Contacts';
      return;
    }
    closeModal('modal-institution-contacts');
    showMasterDataAlert(`Contacts updated for "${data.name}".`, true);
    setTimeout(() => {
      window.location.search = '?section=institutions';
    }, 600);
  } catch (err) {
    alertBox.style.display = 'block';
    alertBox.style.background = '#FEF2F2';
    alertBox.style.color = '#B91C1C';
    alertBox.textContent = 'Network error while updating contacts.';
    submitBtn.disabled = false;
    submitBtn.textContent = 'Update Contacts';
  }
}

async function toggleInstitutionStatus(id, newStatus) {
  if (!confirm(`Are you sure you want to ${newStatus ? 'enable' : 'disable'} this polytechnic institution?`)) return;

  try {
    const res = await fetch(`/api/admin/institutions/${id}/status`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json', 'Accept': 'application/json' },
      body: JSON.stringify({ is_active: newStatus }),
    });
    const data = await res.json();
    if (!res.ok) {
      alert(data.detail || 'Failed to update institution status.');
      return;
    }
    showMasterDataAlert(`Institution status updated.`, true);
    setTimeout(() => {
      window.location.search = '?section=institutions';
    }, 600);
  } catch (err) {
    alert('Network error while updating institution status.');
  }
}

async function deleteInstitution(id, name) {
  if (!confirm(`Are you sure you want to delete polytechnic "${name}"? This action cannot be undone.`)) return;

  try {
    const res = await fetch(`/api/admin/institutions/${id}`, {
      method: 'DELETE',
      headers: { 'Accept': 'application/json' },
    });
    const data = await res.json();
    if (!res.ok) {
      alert(data.detail || 'Cannot delete institution with existing registered projects.');
      return;
    }
    showMasterDataAlert(`Polytechnic "${name}" deleted successfully.`, true);
    setTimeout(() => {
      window.location.search = '?section=institutions';
    }, 600);
  } catch (err) {
    alert('Network error while deleting institution.');
  }
}
