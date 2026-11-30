/**
 * POLYTECHFEST 2026–27 — Enterprise Interactive Client Engine
 * Micro-interactions, spotlight cards, scroll reveal, animated counters & toasts
 */

(function () {
  'use strict';

  const prefersReducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  // 1. Scroll Progress Bar
  const progressBar = document.createElement('div');
  progressBar.id = 'scroll-progress';
  document.body.prepend(progressBar);

  window.addEventListener('scroll', () => {
    const winScroll = document.body.scrollTop || document.documentElement.scrollTop;
    const height = document.documentElement.scrollHeight - document.documentElement.clientHeight;
    const scrolled = height > 0 ? (winScroll / height) * 100 : 0;
    progressBar.style.width = scrolled + '%';

    // Sticky nav shadow
    const header = document.querySelector('.site-header');
    if (header) {
      if (winScroll > 20) {
        header.classList.add('scrolled');
      } else {
        header.classList.remove('scrolled');
      }
    }

    // Back to top button visibility
    const backToTop = document.getElementById('back-to-top');
    if (backToTop) {
      if (winScroll > 300) {
        backToTop.classList.add('visible');
      } else {
        backToTop.classList.remove('visible');
      }
    }
  }, { passive: true });

  // 2. Scroll-Triggered Reveal Animations
  if (!prefersReducedMotion && 'IntersectionObserver' in window) {
    const revealObserver = new IntersectionObserver((entries, observer) => {
      entries.forEach(entry => {
        if (entry.isIntersecting) {
          entry.target.classList.add('reveal-visible');
          observer.unobserve(entry.target);
        }
      });
    }, { threshold: 0.1, rootMargin: '0px 0px -40px 0px' });

    document.querySelectorAll('.reveal-init').forEach(el => {
      revealObserver.observe(el);
    });
  } else {
    document.querySelectorAll('.reveal-init').forEach(el => {
      el.classList.add('reveal-visible');
    });
  }

  // 3. Viewport-Triggered Animated Numerical Counters
  if ('IntersectionObserver' in window) {
    const counterObserver = new IntersectionObserver((entries, observer) => {
      entries.forEach(entry => {
        if (entry.isIntersecting) {
          const el = entry.target;
          const target = parseFloat(el.getAttribute('data-count') || '0');
          const duration = parseInt(el.getAttribute('data-duration') || '1200', 10);
          const decimals = parseInt(el.getAttribute('data-decimals') || '0', 10);
          const prefix = el.getAttribute('data-prefix') || '';
          const suffix = el.getAttribute('data-suffix') || '';

          let startTime = null;
          function animateCount(timestamp) {
            if (!startTime) startTime = timestamp;
            const progress = Math.min((timestamp - startTime) / duration, 1);
            // Ease out quad
            const easeProgress = 1 - (1 - progress) * (1 - progress);
            const currentVal = target * easeProgress;
            el.textContent = prefix + (decimals > 0 ? currentVal.toFixed(decimals) : Math.floor(currentVal).toLocaleString()) + suffix;

            if (progress < 1) {
              requestAnimationFrame(animateCount);
            } else {
              el.textContent = prefix + (decimals > 0 ? target.toFixed(decimals) : target.toLocaleString()) + suffix;
            }
          }

          requestAnimationFrame(animateCount);
          observer.unobserve(el);
        }
      });
    }, { threshold: 0.2 });

    document.querySelectorAll('[data-count]').forEach(el => {
      counterObserver.observe(el);
    });
  }

  // 4. Subtle Cursor Spotlight on Cards
  if (!prefersReducedMotion) {
    document.addEventListener('mousemove', (e) => {
      document.querySelectorAll('.spotlight-card').forEach(card => {
        const rect = card.getBoundingClientRect();
        const x = e.clientX - rect.left;
        const y = e.clientY - rect.top;
        card.style.setProperty('--mouse-x', `${x}px`);
        card.style.setProperty('--mouse-y', `${y}px`);
      });
    });
  }

  // 5. Back to Top Button
  const backBtn = document.createElement('button');
  backBtn.id = 'back-to-top';
  backBtn.setAttribute('aria-label', 'Back to top');
  backBtn.innerHTML = `
    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
      <polyline points="18 15 12 9 6 15"></polyline>
    </svg>
  `;
  document.body.appendChild(backBtn);

  backBtn.addEventListener('click', () => {
    window.scrollTo({ top: 0, behavior: 'smooth' });
  });

  // 6. Mobile Navigation Drawer Toggle
  const mobileToggle = document.querySelector('.mobile-nav-toggle');
  const mobileDrawer = document.querySelector('.mobile-nav-drawer');
  if (mobileToggle && mobileDrawer) {
    mobileToggle.addEventListener('click', () => {
      const isOpen = mobileDrawer.classList.toggle('open');
      mobileToggle.setAttribute('aria-expanded', isOpen ? 'true' : 'false');
    });

    // Close when clicking outside
    document.addEventListener('click', (e) => {
      if (!mobileToggle.contains(e.target) && !mobileDrawer.contains(e.target)) {
        mobileDrawer.classList.remove('open');
        mobileToggle.setAttribute('aria-expanded', 'false');
      }
    });
  }

  // 7. Toast Notification Utility (Global helper)
  let toastContainer = document.getElementById('toast-container');
  if (!toastContainer) {
    toastContainer = document.createElement('div');
    toastContainer.id = 'toast-container';
    document.body.appendChild(toastContainer);
  }

  window.showToast = function (message, type = 'info', duration = 4000) {
    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;

    let icon = `
      <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
        <circle cx="12" cy="12" r="10"></circle><line x1="12" y1="16" x2="12" y2="12"></line><line x1="12" y1="8" x2="12.01" y2="8"></line>
      </svg>
    `;
    if (type === 'success') {
      icon = `
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#16a34a" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"></path><polyline points="22 4 12 14.01 9 11.01"></polyline>
        </svg>
      `;
    } else if (type === 'error' || type === 'danger') {
      icon = `
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#dc2626" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <circle cx="12" cy="12" r="10"></circle><line x1="15" y1="9" x2="9" y2="15"></line><line x1="9" y1="9" x2="15" y2="15"></line>
        </svg>
      `;
    }

    toast.innerHTML = `
      <div style="flex-shrink: 0;">${icon}</div>
      <div style="flex: 1; font-weight: 500;">${message}</div>
    `;

    toastContainer.appendChild(toast);

    setTimeout(() => {
      toast.style.opacity = '0';
      toast.style.transform = 'translateY(10px)';
      toast.style.transition = 'all 0.3s ease';
      setTimeout(() => toast.remove(), 300);
    }, duration);
  };

  // 8. Interactive Tab Switching Helper
  window.initTabs = function (containerSelector) {
    const container = document.querySelector(containerSelector);
    if (!container) return;

    const tabs = container.querySelectorAll('[data-tab-target]');
    const contents = container.querySelectorAll('[data-tab-content]');

    tabs.forEach(tab => {
      tab.addEventListener('click', () => {
        const targetId = tab.getAttribute('data-tab-target');

        tabs.forEach(t => t.classList.remove('active'));
        contents.forEach(c => c.style.display = 'none');

        tab.classList.add('active');
        const targetContent = container.querySelector(`[data-tab-content="${targetId}"]`);
        if (targetContent) targetContent.style.display = 'block';
      });
    });
  };

  // 9. Password Visibility Toggle Engine
  function setupPasswordToggles() {
    document.querySelectorAll('.btn-password-toggle').forEach(btn => {
      // Prevent duplicate listener registration
      if (btn.dataset.toggleInitialized) return;
      btn.dataset.toggleInitialized = 'true';

      btn.addEventListener('click', (e) => {
        e.preventDefault();
        const wrapper = btn.closest('.password-input-wrapper') || btn.parentElement;
        const input = wrapper ? wrapper.querySelector('input') : null;
        if (!input) return;

        const isPassword = input.type === 'password';
        input.type = isPassword ? 'text' : 'password';

        const eyeShow = btn.querySelector('.eye-show');
        const eyeHide = btn.querySelector('.eye-hide');

        if (isPassword) {
          if (eyeShow) eyeShow.style.display = 'none';
          if (eyeHide) eyeHide.style.display = 'block';
          btn.classList.add('active');
          btn.setAttribute('title', 'Hide password');
          btn.setAttribute('aria-label', 'Hide password');
        } else {
          if (eyeShow) eyeShow.style.display = 'block';
          if (eyeHide) eyeHide.style.display = 'none';
          btn.classList.remove('active');
          btn.setAttribute('title', 'Show password');
          btn.setAttribute('aria-label', 'Show password');
        }
      });
    });
  }

  // 10. Dashboard Sidebar Mobile Toggle, Smooth Scrolling & Active Link Engine
  function setupDashboardSidebar() {
    const toggleBtn = document.getElementById('sidebar-toggle-btn');
    const sidebar = document.getElementById('dashboard-sidebar');
    const backdrop = document.getElementById('sidebar-backdrop');

    if (toggleBtn && sidebar) {
      toggleBtn.addEventListener('click', () => {
        sidebar.classList.toggle('open');
        if (backdrop) backdrop.classList.toggle('active');
      });
    }

    if (backdrop && sidebar) {
      backdrop.addEventListener('click', () => {
        sidebar.classList.remove('open');
        backdrop.classList.remove('active');
      });
    }

    function closeMobileSidebar() {
      if (sidebar && sidebar.classList.contains('open')) {
        sidebar.classList.remove('open');
        if (backdrop) backdrop.classList.remove('active');
      }
    }

    // Active state detection
    function updateActiveSidebarItem() {
      const currentPath = window.location.pathname;
      const currentHash = window.location.hash;
      let matched = false;

      // First pass: try to match path + hash
      if (currentHash) {
        document.querySelectorAll('.sidebar-nav-item').forEach(link => {
          const href = link.getAttribute('href');
          if (!href || href === '#' || href.startsWith('http')) return;
          const linkUrl = new URL(link.href, window.location.origin);
          if (linkUrl.pathname === currentPath && linkUrl.hash === currentHash) {
            link.classList.add('active');
            matched = true;
          } else {
            link.classList.remove('active');
          }
        });
      }

      // Second pass: match path exactly if no hash matched
      if (!matched) {
        document.querySelectorAll('.sidebar-nav-item').forEach(link => {
          const href = link.getAttribute('href');
          if (!href || href === '#' || href.startsWith('http')) return;
          const linkUrl = new URL(link.href, window.location.origin);

          if (!linkUrl.hash && (linkUrl.pathname === currentPath || (linkUrl.pathname !== '/dashboard' && linkUrl.pathname !== '/' && currentPath.startsWith(linkUrl.pathname)))) {
            link.classList.add('active');
            matched = true;
          } else {
            link.classList.remove('active');
          }
        });
      }
    }

    // Click handler for all sidebar navigation links
    document.querySelectorAll('.sidebar-nav-item').forEach(link => {
      link.addEventListener('click', (e) => {
        const href = link.getAttribute('href');
        if (!href || href === '#' || href.startsWith('http')) return;

        closeMobileSidebar();

        const linkUrl = new URL(link.href, window.location.origin);

        // Same page with hash anchor (e.g. /dashboard#section-corrections)
        if (linkUrl.pathname === window.location.pathname && linkUrl.hash) {
          const targetId = linkUrl.hash.substring(1);
          const targetEl = document.getElementById(targetId);
          if (targetEl) {
            e.preventDefault();
            history.pushState(null, '', linkUrl.hash);
            targetEl.scrollIntoView({ behavior: 'smooth', block: 'start' });

            document.querySelectorAll('.sidebar-nav-item').forEach(item => item.classList.remove('active'));
            link.classList.add('active');
          }
        } else if (linkUrl.pathname === window.location.pathname && !linkUrl.hash) {
          // Same page top link (e.g. Apex Governance / Operations Dashboard)
          e.preventDefault();
          history.pushState(null, '', linkUrl.pathname);
          window.scrollTo({ top: 0, behavior: 'smooth' });

          document.querySelectorAll('.sidebar-nav-item').forEach(item => item.classList.remove('active'));
          link.classList.add('active');
        }
      });
    });

    // Handle scroll reveal on load if hash is present
    if (window.location.hash) {
      const initialTarget = document.getElementById(window.location.hash.substring(1));
      if (initialTarget) {
        setTimeout(() => {
          initialTarget.scrollIntoView({ behavior: 'smooth', block: 'start' });
        }, 150);
      }
    }

    window.addEventListener('hashchange', updateActiveSidebarItem);
    updateActiveSidebarItem();
  }

  // Run on DOM ready
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => {
      setupPasswordToggles();
      setupDashboardSidebar();
    });
  } else {
    setupPasswordToggles();
    setupDashboardSidebar();
  }

  window.setupPasswordToggles = setupPasswordToggles;

  console.log('Poly Techfest 2026–27 UI Engine Initialized');
})();

