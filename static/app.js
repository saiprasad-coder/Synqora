/* app.js – Shared navigation active states, auth shell & API helpers for SYNQORA */

const SYNQORA = {
  user: null,

  async apiFetch(url, options = {}) {
    const opts = {
      credentials: "same-origin",
      ...options,
      headers: {
        ...(options.body && !(options.body instanceof FormData)
          ? { "Content-Type": "application/json" }
          : {}),
        ...(options.headers || {}),
      },
    };

    const res = await fetch(url, opts);
    const contentType = res.headers.get("content-type") || "";
    const data = contentType.includes("application/json")
      ? await res.json()
      : { detail: await res.text() };

    if (res.status === 401 && !url.includes("/api/auth/login") && !url.includes("/api/auth/me")) {
      const next = encodeURIComponent(window.location.pathname + window.location.search);
      window.location.href = `/login.html?next=${next}`;
      throw new Error("Authentication required.");
    }

    return { ok: res.ok, status: res.status, data };
  },

  escHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  },

  formatNumber(num, maxDecimals = 2) {
    const n = Number(num);
    if (!Number.isFinite(n)) return "0";
    return Number.isInteger(n)
      ? n.toLocaleString()
      : n.toLocaleString(undefined, { maximumFractionDigits: maxDecimals });
  },

  formatDateTime(iso) {
    if (!iso) return "—";
    try {
      return new Date(iso).toLocaleString(undefined, {
        dateStyle: "medium",
        timeStyle: "short",
      });
    } catch {
      return String(iso);
    }
  },

  initials(name) {
    const parts = String(name || "U").trim().split(/\s+/);
    if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
    return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
  },

  initPublicNav() {
    const links = document.querySelectorAll(".site-nav [data-nav]");
    if (!links.length) return;

    const path = window.location.pathname;
    const setActive = (key) => {
      links.forEach((a) => {
        a.classList.toggle("active", a.dataset.nav === key);
      });
    };

    const resolveRouteKey = () => {
      if (path === "/home.html" || path === "/index.html") {
        if (window.location.hash === "#features") return "features";
        return "home";
      }
      if (path.startsWith("/how-it-works")) return "how-it-works";
      if (path.startsWith("/ask")) return "ask";
      if (path === "/" || path.startsWith("/login")) return "login";
      if (path.startsWith("/register")) return "register";
      return "";
    };

    setActive(resolveRouteKey());

    // Mobile drawer toggle
    const menuBtn = document.getElementById("publicMenuBtn");
    const navLinks = document.getElementById("publicNavLinks");
    if (menuBtn && navLinks) {
      menuBtn.addEventListener("click", () => {
        navLinks.classList.toggle("open");
      });
      links.forEach((a) => a.addEventListener("click", () => navLinks.classList.remove("open")));
    }

    // Track hash & scroll section on Home page so Features highlights cleanly
    if (path === "/home.html" || path === "/index.html") {
      window.addEventListener("hashchange", () => setActive(resolveRouteKey()));

      const featuresEl = document.getElementById("features");
      if (featuresEl) {
        window.addEventListener(
          "scroll",
          () => {
            const rect = featuresEl.getBoundingClientRect();
            const headerOffset = 150;
            if (rect.top <= headerOffset && rect.bottom > headerOffset) {
              setActive("features");
            } else if (window.scrollY < 260) {
              setActive("home");
            }
          },
          { passive: true }
        );
      }
    }
  },

  async initAuthShell(activeKey) {
    // Highlight sidebar active link immediately based on current page
    document.querySelectorAll(".sidebar-link[data-sidebar]").forEach((el) => {
      el.classList.toggle("active", el.dataset.sidebar === activeKey);
    });

    // Mobile sidebar controls
    const sidebar = document.getElementById("appSidebar");
    const overlay = document.getElementById("sidebarOverlay");
    const openBtn = document.getElementById("mobileMenuBtn");
    const closeBtn = document.getElementById("sidebarCloseBtn");

    const toggleSidebar = (show) => {
      if (sidebar) sidebar.classList.toggle("open", show);
      if (overlay) overlay.classList.toggle("open", show);
    };

    if (openBtn) openBtn.addEventListener("click", () => toggleSidebar(true));
    if (closeBtn) closeBtn.addEventListener("click", () => toggleSidebar(false));
    if (overlay) overlay.addEventListener("click", () => toggleSidebar(false));

    // Popovers (Notifications & Profile menu)
    const notifBtn = document.getElementById("notifBtn");
    const notifMenu = document.getElementById("notifMenu");
    const profileBtn = document.getElementById("profileBtn");
    const profileMenu = document.getElementById("profileMenu");

    const closeAllPopovers = () => {
      if (notifMenu) notifMenu.classList.remove("open");
      if (profileMenu) profileMenu.classList.remove("open");
    };

    if (notifBtn && notifMenu) {
      notifBtn.addEventListener("click", (e) => {
        e.stopPropagation();
        const isOpen = notifMenu.classList.contains("open");
        closeAllPopovers();
        if (!isOpen) notifMenu.classList.add("open");
      });
    }

    if (profileBtn && profileMenu) {
      profileBtn.addEventListener("click", (e) => {
        e.stopPropagation();
        const isOpen = profileMenu.classList.contains("open");
        closeAllPopovers();
        if (!isOpen) profileMenu.classList.add("open");
      });
    }

    document.addEventListener("click", closeAllPopovers);

    // Wire logout buttons
    document.querySelectorAll("[data-logout]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          await SYNQORA.apiFetch("/api/auth/logout", { method: "POST" });
        } finally {
          window.location.href = "/login.html";
        }
      });
    });

    // Fetch current authenticated user
    try {
      const { ok, data } = await SYNQORA.apiFetch("/api/auth/me");
      if (!ok || !data.user) {
        window.location.href = `/login.html?next=${encodeURIComponent(window.location.pathname)}`;
        return null;
      }
      SYNQORA.user = data.user;
      SYNQORA.applyUserToShell(data.user);
      return data.user;
    } catch {
      window.location.href = `/login.html?next=${encodeURIComponent(window.location.pathname)}`;
      return null;
    }
  },

  applyUserToShell(user) {
    const firstName = (user.full_name || "User").split(/\s+/)[0];
    document.querySelectorAll("[data-user-first]").forEach((el) => {
      el.textContent = firstName;
    });
    document.querySelectorAll("[data-user-name]").forEach((el) => {
      el.textContent = user.full_name || "User";
    });
    document.querySelectorAll("[data-user-email]").forEach((el) => {
      el.textContent = user.email || "";
    });
    document.querySelectorAll("[data-org-name]").forEach((el) => {
      el.textContent = user.organization_name || "Organization";
    });
    document.querySelectorAll("[data-user-initials]").forEach((el) => {
      el.textContent = SYNQORA.initials(user.full_name);
    });
  },

  populateNotifications(items) {
    const list = document.getElementById("notifList");
    const dot = document.getElementById("notifDot");
    if (!list) return;

    if (!items || !items.length) {
      list.innerHTML = `<div class="notif-item"><strong>No recent alerts</strong>Your workspace is up to date.</div>`;
      if (dot) dot.style.display = "none";
      return;
    }

    if (dot) dot.style.display = "block";
    list.innerHTML = items
      .map(
        (n) =>
          `<div class="notif-item"><strong>${SYNQORA.escHtml(n.title)}</strong>${SYNQORA.escHtml(n.detail)}</div>`
      )
      .join("");
  },

  wirePasswordToggles() {
    document.querySelectorAll(".toggle-password").forEach((btn) => {
      btn.addEventListener("click", () => {
        const targetId = btn.dataset.target;
        const input = document.getElementById(targetId);
        if (!input) return;
        const showing = input.type === "text";
        input.type = showing ? "password" : "text";
        btn.textContent = showing ? "Show" : "Hide";
        btn.setAttribute("aria-label", showing ? "Show password" : "Hide password");
      });
    });
  },
};

document.addEventListener("DOMContentLoaded", () => {
  SYNQORA.initPublicNav();
  SYNQORA.wirePasswordToggles();
});
