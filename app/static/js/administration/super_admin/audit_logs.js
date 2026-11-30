/**
 * POLYTECHFEST 2026–27 — Super Admin Audit Logs Inspector
 * Vanilla JavaScript Controller (Read-Only Event Telemetry, Filtering & Inspection)
 */

document.addEventListener("DOMContentLoaded", function () {
  initAuditModal();
  initAuditExport();
  initFilterValidation();
});

/**
 * Initialize Audit Record Inspection Modal
 */
function initAuditModal() {
  const modal = document.getElementById("audit-detail-modal");
  const closeBtn = document.getElementById("modal-close-btn");
  const dismissBtn = document.getElementById("modal-dismiss-btn");

  if (!modal) return;

  function closeModal() {
    modal.style.display = "none";
    document.body.style.overflow = "";
  }

  function openModal() {
    modal.style.display = "flex";
    document.body.style.overflow = "hidden";
  }

  if (closeBtn) closeBtn.addEventListener("click", closeModal);
  if (dismissBtn) dismissBtn.addEventListener("click", closeModal);

  // Close on backdrop click
  modal.addEventListener("click", function (e) {
    if (e.target === modal) {
      closeModal();
    }
  });

  // Close on Escape key
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && modal.style.display === "flex") {
      closeModal();
    }
  });

  // Attach click listener to table inspect buttons
  document.querySelectorAll(".view-audit-btn").forEach(function (btn) {
    btn.addEventListener("click", function () {
      const raw = btn.getAttribute("data-audit");
      const logId = btn.getAttribute("data-audit-id");

      if (raw) {
        try {
          const logData = JSON.parse(raw);
          populateModal(logData);
          openModal();
          return;
        } catch (e) {
          console.error("Failed to parse embedded audit JSON:", e);
        }
      }

      // Fallback: Fetch directly from API
      if (logId) {
        fetchAuditLogById(logId, openModal);
      }
    });
  });
}

/**
 * Fetch a single audit log from the API if embedded JSON is missing
 */
function fetchAuditLogById(logId, onSuccess) {
  fetch(`/api/admin/audit-logs/${logId}`)
    .then(function (res) {
      if (!res.ok) throw new Error("Audit log record not found");
      return res.json();
    })
    .then(function (data) {
      populateModal({
        id: data.id,
        action: data.action,
        actor_name: data.user_name || (data.user_id ? `User #${data.user_id}` : "System"),
        actor_email: data.user_email || "—",
        actor_role: data.user_role || "SYSTEM",
        timestamp_ist: data.created_at ? new Date(data.created_at).toLocaleString("en-IN") : "—",
        target_table: data.target_table || "—",
        target_record_id: data.target_record_id,
        ip_address: data.ip_address || "Local",
        before_state: data.before_state,
        after_state: data.after_state,
      });
      if (onSuccess) onSuccess();
    })
    .catch(function (err) {
      console.error("Failed to fetch audit log:", err);
      alert("Unable to load audit log details: " + err.message);
    });
}

/**
 * Populate modal fields using safe DOM APIs (no unsafe innerHTML injection)
 */
function populateModal(data) {
  const logIdEl = document.getElementById("modal-log-id");
  const actionEl = document.getElementById("modal-log-action");
  const timestampEl = document.getElementById("modal-log-timestamp");
  const actorEl = document.getElementById("modal-log-actor");
  const roleEl = document.getElementById("modal-log-role");
  const targetEl = document.getElementById("modal-log-target");
  const ipEl = document.getElementById("modal-log-ip");
  const beforeBox = document.getElementById("modal-before-state");
  const afterBox = document.getElementById("modal-after-state");

  if (logIdEl) logIdEl.textContent = `#${data.id || "0"}`;
  if (actionEl) actionEl.textContent = data.action || "UNKNOWN";
  if (timestampEl) timestampEl.textContent = data.timestamp_ist || "—";
  if (actorEl) {
    actorEl.textContent = data.actor_name
      ? `${data.actor_name} (${data.actor_email || "no email"})`
      : "System";
  }
  if (roleEl) roleEl.textContent = data.actor_role || "SYSTEM";
  if (targetEl) {
    const recId = data.target_record_id ? ` (ID #${data.target_record_id})` : "";
    targetEl.textContent = `${data.target_table || "—"}${recId}`;
  }
  if (ipEl) ipEl.textContent = data.ip_address || "Local";

  // Render before and after JSON states safely
  renderSafeJsonViewer(beforeBox, data.before_state);
  renderSafeJsonViewer(afterBox, data.after_state);
}

/**
 * Format and render JSON safely with syntax highlighting using DOM elements
 */
function renderSafeJsonViewer(container, obj) {
  if (!container) return;

  // Clear existing content
  while (container.firstChild) {
    container.removeChild(container.firstChild);
  }

  if (obj === null || obj === undefined || (typeof obj === "object" && Object.keys(obj).length === 0)) {
    const nullSpan = document.createElement("span");
    nullSpan.className = "json-null";
    nullSpan.textContent = "None (No state recorded)";
    container.appendChild(nullSpan);
    return;
  }

  try {
    const formattedLines = JSON.stringify(obj, null, 2).split("\n");
    formattedLines.forEach(function (line, index) {
      const lineSpan = document.createElement("div");

      // Match key: "key":
      const keyMatch = line.match(/^(\s*)"([^"]+)":\s*(.*)$/);
      if (keyMatch) {
        const indent = keyMatch[1];
        const keyName = keyMatch[2];
        const rawVal = keyMatch[3];

        lineSpan.appendChild(document.createTextNode(indent));

        const keySpan = document.createElement("span");
        keySpan.className = "json-key";
        keySpan.textContent = `"${keyName}"`;
        lineSpan.appendChild(keySpan);

        lineSpan.appendChild(document.createTextNode(": "));

        const valSpan = createValueSpan(rawVal);
        lineSpan.appendChild(valSpan);
      } else {
        lineSpan.appendChild(createValueSpan(line));
      }

      container.appendChild(lineSpan);
    });
  } catch (e) {
    container.textContent = String(obj);
  }
}

/**
 * Helper to create a syntax-highlighted value span
 */
function createValueSpan(valStr) {
  const span = document.createElement("span");
  const trimmed = valStr.trim();

  if (trimmed === "[REDACTED]" || trimmed === '"[REDACTED]"' || trimmed === '"[REDACTED]",') {
    span.className = "json-redacted";
    span.textContent = valStr;
  } else if (/^"[^"]*"?,?$/.test(trimmed)) {
    span.className = "json-string";
    span.textContent = valStr;
  } else if (/^-?\d+(\.\d+)?,?$/.test(trimmed)) {
    span.className = "json-number";
    span.textContent = valStr;
  } else if (/^(true|false),?$/.test(trimmed)) {
    span.className = "json-boolean";
    span.textContent = valStr;
  } else if (/^null,?$/.test(trimmed)) {
    span.className = "json-null";
    span.textContent = valStr;
  } else {
    span.textContent = valStr;
  }

  return span;
}

/**
 * Client-Side CSV Export for Visible Audit Log Entries
 */
function initAuditExport() {
  const exportBtn = document.getElementById("export-audit-csv-btn");
  if (!exportBtn) return;

  exportBtn.addEventListener("click", function () {
    const table = document.getElementById("audit-logs-table");
    if (!table) return;

    const rows = table.querySelectorAll("tbody tr");
    if (rows.length === 0 || rows[0].querySelector("td[colspan]")) {
      alert("No audit records available to export.");
      return;
    }

    const headers = ["Log ID", "Timestamp (IST)", "Actor Name", "Actor Email", "Role", "Action", "Target Table", "Record ID", "Client IP"];
    const csvRows = [headers.join(",")];

    rows.forEach(function (row) {
      const inspectBtn = row.querySelector(".view-audit-btn");
      if (!inspectBtn) return;

      const raw = inspectBtn.getAttribute("data-audit");
      if (raw) {
        try {
          const d = JSON.parse(raw);
          const line = [
            `"${d.id || ""}"`,
            `"${d.timestamp_ist || ""}"`,
            `"${(d.actor_name || "").replace(/"/g, '""')}"`,
            `"${(d.actor_email || "").replace(/"/g, '""')}"`,
            `"${d.actor_role || ""}"`,
            `"${d.action || ""}"`,
            `"${d.target_table || ""}"`,
            `"${d.target_record_id || ""}"`,
            `"${d.ip_address || ""}"`,
          ];
          csvRows.push(line.join(","));
        } catch (e) {
          // ignore row
        }
      }
    });

    const csvContent = "data:text/csv;charset=utf-8," + encodeURIComponent(csvRows.join("\n"));
    const link = document.createElement("a");
    const todayStr = new Date().toISOString().split("T")[0];
    link.setAttribute("href", csvContent);
    link.setAttribute("download", `polytechfest_audit_logs_${todayStr}.csv`);
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  });
}

/**
 * Filter Form Validation (Prevents start_date > end_date)
 */
function initFilterValidation() {
  const form = document.getElementById("audit-filter-form");
  if (!form) return;

  form.addEventListener("submit", function (e) {
    const startInput = document.getElementById("filter-start-date");
    const endInput = document.getElementById("filter-end-date");

    if (startInput && endInput && startInput.value && endInput.value) {
      if (startInput.value > endInput.value) {
        e.preventDefault();
        alert("Filter Error: The 'From' date cannot be after the 'To' date.");
        startInput.focus();
      }
    }
  });
}

/**
 * Global Page Size Handler
 */
window.changePageSize = function (newSize) {
  const url = new URL(window.location.href);
  url.searchParams.set("page_size", newSize);
  url.searchParams.set("page", "1");
  window.location.href = url.toString();
};
