/**
 * POLYTECHFEST 2026–27 — SHARED ADMINISTRATION SHELL CONTROLLER
 * Handles mobile drawer toggle, active navigation highlighting, and read-only viewing season switcher.
 */
(function () {
  'use strict';

  function initAdminShell() {
    initMobileDrawer();
    initActiveNavHighlighting();
    initViewingSeasonSwitcher();
  }

  /**
   * 1. Mobile Drawer Toggle & Backdrop Management
   */
  function initMobileDrawer() {
    const toggleBtn = document.getElementById('admin-sidebar-toggle-btn');
    const closeBtn = document.getElementById('admin-sidebar-close-btn');
    const sidebar = document.getElementById('admin-sidebar');
    const backdrop = document.getElementById('admin-sidebar-backdrop');

    if (!sidebar) return;

    function openDrawer() {
      sidebar.classList.add('open');
      if (backdrop) backdrop.classList.add('open');
      if (toggleBtn) toggleBtn.setAttribute('aria-expanded', 'true');
      document.body.style.overflow = 'hidden'; // Prevent background scrolling
    }

    function closeDrawer() {
      sidebar.classList.remove('open');
      if (backdrop) backdrop.classList.remove('open');
      if (toggleBtn) toggleBtn.setAttribute('aria-expanded', 'false');
      document.body.style.overflow = '';
    }

    if (toggleBtn) {
      toggleBtn.addEventListener('click', function (e) {
        e.preventDefault();
        if (sidebar.classList.contains('open')) {
          closeDrawer();
        } else {
          openDrawer();
        }
      });
    }

    if (closeBtn) {
      closeBtn.addEventListener('click', function (e) {
        e.preventDefault();
        closeDrawer();
      });
    }

    if (backdrop) {
      backdrop.addEventListener('click', function () {
        closeDrawer();
      });
    }

    // Keyboard support: close on Escape
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && sidebar.classList.contains('open')) {
        closeDrawer();
      }
    });

    // Close mobile drawer when a nav link is clicked
    const navLinks = sidebar.querySelectorAll('.admin-nav-item');
    navLinks.forEach(function (link) {
      link.addEventListener('click', function () {
        if (window.innerWidth <= 1024) {
          closeDrawer();
        }
      });
    });
  }

  /**
   * 2. Active Navigation Link Highlighting
   * Handles path and hash-based anchor navigation for both Super Admin and Admin menus.
   */
  function initActiveNavHighlighting() {
    function updateActiveState() {
      const currentPath = window.location.pathname.toLowerCase().replace(/\/$/, '');
      const currentHash = window.location.hash.toLowerCase();
      const navLinks = document.querySelectorAll('.admin-nav-item');

      let matchedLink = null;

      // First pass: try matching exact path + hash (for anchor-linked items like /dashboard#section-validators)
      if (currentHash) {
        navLinks.forEach(function (link) {
          const href = link.getAttribute('href') || '';
          const [linkPath, linkHash] = href.toLowerCase().split('#');
          const cleanLinkPath = (linkPath || '').replace(/\/$/, '');
          const cleanLinkHash = linkHash ? '#' + linkHash : '';

          if (cleanLinkPath === currentPath && cleanLinkHash === currentHash) {
            matchedLink = link;
          }
        });
      }

      // Second pass: if no hash match, match path exactly or prefix
      if (!matchedLink) {
        let longestMatchLength = -1;

        navLinks.forEach(function (link) {
          const href = link.getAttribute('href') || '';
          const [linkPath] = href.toLowerCase().split('#');
          const cleanLinkPath = (linkPath || '').replace(/\/$/, '');

          if (!cleanLinkPath) return;

          // Exact match
          if (cleanLinkPath === currentPath) {
            matchedLink = link;
            longestMatchLength = 9999;
          } else if (
            currentPath.startsWith(cleanLinkPath) &&
            cleanLinkPath !== '/admin' &&
            cleanLinkPath !== '/dashboard' &&
            cleanLinkPath.length > longestMatchLength
          ) {
            matchedLink = link;
            longestMatchLength = cleanLinkPath.length;
          }
        });
      }

      // Apply active class
      navLinks.forEach(function (link) {
        if (link === matchedLink) {
          link.classList.add('active');
          link.setAttribute('aria-current', 'page');
        } else {
          link.classList.remove('active');
          link.removeAttribute('aria-current');
        }
      });
    }

    updateActiveState();

    // Listen to hash change for in-page anchors
    window.addEventListener('hashchange', updateActiveState);
  }

  /**
   * 3. Read-Only Viewing Season Switcher Dropdown
   * Strictly GET query parameter update (?edition_id=X). Never executes POST or mutations.
   */
  function initViewingSeasonSwitcher() {
    const select = document.getElementById('admin-viewing-edition-select');
    if (!select) return;

    select.addEventListener('change', function () {
      const selectedEditionId = this.value;
      if (!selectedEditionId) return;

      const url = new URL(window.location.href);
      url.searchParams.set('edition_id', selectedEditionId);

      // Perform clean GET navigation
      window.location.assign(url.toString());
    });
  }

  // Initialize when DOM is ready
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initAdminShell);
  } else {
    initAdminShell();
  }
})();
