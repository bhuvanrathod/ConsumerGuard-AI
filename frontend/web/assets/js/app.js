/* Application shell: header, navigation, footer, sign-in state and page routing. */

import { api, whenSessionEnds } from "./api.js";
import { h, icon, replace, toast, DISCLAIMER } from "./ui.js";
import { home } from "./pages/home.js";
import { login, signup, adminLogin } from "./pages/auth.js";
import { assistant, resetAssistant, assistantAddress } from "./pages/assistant.js";
import { sources, guidance, about } from "./pages/info.js";
import { account } from "./pages/account.js";
import { admin } from "./pages/admin.js";

const ROUTES = {
  "/": { title: "Home", page: home },
  "/assistant": { title: "AI Complaint Assistant", page: assistant, access: "user", wide: true },
  "/sources": { title: "Legal Sources", page: sources },
  "/guidance": { title: "Complaint Guidance", page: guidance },
  "/about": { title: "About", page: about },
  "/login": { title: "Log in", page: login },
  "/signup": { title: "Sign up", page: signup },
  "/account": { title: "My account", page: account, access: "user" },
  "/admin/login": { title: "Administrator login", page: adminLogin },
  "/admin": { title: "Admin dashboard", page: admin("overview"), access: "admin" },
  "/admin/documents": { title: "Documents", page: admin("documents"), access: "admin" },
  "/admin/maintenance": { title: "Maintenance", page: admin("maintenance"), access: "admin" },
  "/admin/diagnostics": { title: "Retrieval diagnostics", page: admin("diagnostics"), access: "admin" },
  "/admin/users": { title: "Users", page: admin("users"), access: "admin" },
};

const NAV = [
  ["/", "Home"],
  ["/assistant", "AI Assistant"],
  ["/sources", "Legal Sources"],
  ["/guidance", "Complaint Guidance"],
  ["/about", "About"],
];

const state = { user: null, ready: false };
let cleanup = null;

/* ---- Sign-in state ----------------------------------------------------- */

function forgetWorkspace() {
  resetAssistant();
  for (const key of Object.keys(sessionStorage)) {
    if (key.startsWith("cg-")) sessionStorage.removeItem(key);
  }
}

/* Anything kept in this tab belongs to one account and is cleared for any other. */
function setUser(user) {
  if (user) {
    if (sessionStorage.getItem("cg-owner") !== String(user.id)) {
      forgetWorkspace();
      sessionStorage.setItem("cg-owner", String(user.id));
    }
  } else if (state.user) {
    forgetWorkspace();
  }
  state.user = user;
  renderHeader();
  renderFooter();
}

async function signedIn(next) {
  const result = await api.session();
  if (!result.ok || !result.data.user) {
    toast("You were not signed in. Check that your browser allows cookies.");
    return;
  }
  setUser(result.data.user);
  navigate(next);
}

async function signOut() {
  const result = await api.logout();
  if (!result.ok) {
    toast(result.error);
    return;
  }
  setUser(null);
  navigate("/");
  toast("You have been logged out.");
}

whenSessionEnds(() => {
  if (!state.user) return;
  setUser(null);
  toast("Your session has ended. Please log in again.");
  render();
});

/* Another tab may have logged out or switched accounts. */
document.addEventListener("visibilitychange", async () => {
  if (document.visibilityState !== "visible" || !state.ready) return;
  const result = await api.session();
  if (!result.ok) return;
  const user = result.data.user;
  if ((user && user.id) !== (state.user && state.user.id)) {
    setUser(user);
    render();
  }
});

/* ---- Header ------------------------------------------------------------ */

function brand() {
  return h("a", { class: "brand", href: "/" },
    h("img", { src: "/assets/logo.svg", alt: "", width: "32", height: "32" }),
    h("span", null, "ConsumerGuard AI"));
}

function themeToggle() {
  const dark = window.cgTheme.get() === "dark";
  return h("button", {
    type: "button", class: "theme-toggle", role: "switch", "aria-checked": String(dark),
    "aria-label": "Dark theme", title: dark ? "Switch to light theme" : "Switch to dark theme",
    onclick: () => window.cgTheme.set(dark ? "light" : "dark"),
  }, icon("sun"), icon("moon"), h("span", { class: "theme-knob", "aria-hidden": "true" }));
}

function accountMenu() {
  if (!state.user) {
    return h("div", { class: "auth-links" },
      h("a", { class: "btn btn-quiet", href: "/login" }, "Log in"),
      h("a", { class: "btn btn-primary", href: "/signup" }, "Sign up"));
  }
  const panel = h("div", { class: "menu-panel", id: "account-menu", hidden: true },
    h("p", { class: "menu-email" }, state.user.email),
    h("a", { href: "/account" }, "My account"),
    state.user.is_admin && h("a", { href: "/admin" }, "Admin dashboard"),
    h("button", { type: "button", onclick: signOut }, "Log out"));
  const button = h("button", {
    type: "button", class: "account-button", "aria-haspopup": "true", "aria-expanded": "false",
    "aria-controls": "account-menu",
    onclick: () => {
      panel.hidden = !panel.hidden;
      button.setAttribute("aria-expanded", String(!panel.hidden));
    },
  },
    h("span", { class: "avatar", "aria-hidden": "true" }, state.user.username.charAt(0).toUpperCase()),
    h("span", { class: "account-name" }, state.user.username));
  return h("div", { class: "account-menu" }, button, panel);
}

function closeMenus(except) {
  for (const panel of document.querySelectorAll(".account-menu .menu-panel")) {
    if (!panel.parentElement.contains(except)) {
      panel.hidden = true;
      panel.previousElementSibling.setAttribute("aria-expanded", "false");
    }
  }
}

function renderHeader() {
  const path = location.pathname;
  const nav = h("nav", { class: "main-nav", id: "main-nav", "aria-label": "Main" },
    NAV.map(([href, label]) => h("a", {
      href: href === "/assistant" ? assistantAddress() : href,
      "aria-current": path === href ? "page" : null,
    }, label)),
    !state.user && [
      h("a", { class: "narrow-only", href: "/login" }, "Log in"),
      h("a", { class: "tiny-only", href: "/signup" }, "Sign up"),
    ]);
  const header = document.getElementById("site-header");
  const menuButton = h("button", {
    type: "button", class: "nav-toggle", "aria-controls": "main-nav", "aria-expanded": "false",
    "aria-label": "Menu",
    onclick: () => {
      const open = header.classList.toggle("nav-open");
      menuButton.setAttribute("aria-expanded", String(open));
      replace(menuButton, icon(open ? "x" : "menu"));
    },
  }, icon("menu"));
  header.classList.remove("nav-open");
  replace(header, h("div", { class: "container header-row" },
    brand(), nav, h("div", { class: "header-actions" }, themeToggle(), accountMenu(), menuButton)));
}

/* ---- Footer ------------------------------------------------------------ */

function renderFooter() {
  const column = (title, links) => h("div", null,
    h("h2", null, title),
    h("ul", null, links.map(([href, label]) => h("li", null,
      href.startsWith("http")
        ? h("a", { href, target: "_blank", rel: "noopener noreferrer" }, label)
        : h("a", { href }, label)))));
  replace(document.getElementById("site-footer"),
    h("div", { class: "container footer-grid" },
      h("div", { class: "footer-about" },
        h("p", { class: "footer-brand" }, "ConsumerGuard AI"),
        h("p", null, "Helping consumers in India understand their rights and prepare complaints.")),
      column("Explore", [["/assistant", "AI Complaint Assistant"], ["/sources", "Legal Sources"],
        ["/guidance", "Complaint Guidance"], ["/about", "About"]]),
      column("Account", !state.user
        ? [["/login", "Log in"], ["/signup", "Sign up"], ["/admin/login", "Admin login"]]
        : [["/account", "My account"], ["/assistant", "My conversations"],
          state.user.is_admin ? ["/admin", "Admin dashboard"] : ["/admin/login", "Admin login"]]),
      column("Official help", [["https://consumerhelpline.gov.in", "National Consumer Helpline"],
        ["https://consumeraffairs.gov.in", "Department of Consumer Affairs"], ["tel:1915", "Call 1915"]])),
    h("div", { class: "container footer-bottom" },
      h("p", null, DISCLAIMER),
      h("p", null, `© ${new Date().getFullYear()} ConsumerGuard AI`)));
}

/* ---- Routing ----------------------------------------------------------- */

export function navigate(address, { replaceEntry = false } = {}) {
  history[replaceEntry ? "replaceState" : "pushState"](null, "", address);
  render();
}

function notFound() {
  return h("div", { class: "container narrow section" },
    h("h1", null, "Page not found"),
    h("p", null, "The page you asked for does not exist."),
    h("a", { class: "btn btn-primary", href: "/" }, "Go to the home page"));
}

function render() {
  const path = location.pathname.replace(/\/+$/, "") || "/";
  const route = ROUTES[path];

  if (route && route.access) {
    const target = encodeURIComponent(path + location.search);
    if (route.access === "admin" && !(state.user && state.user.is_admin)) {
      navigate("/admin/login", { replaceEntry: true });
      return;
    }
    if (route.access === "user" && !state.user) {
      navigate(`/login?next=${target}`, { replaceEntry: true });
      return;
    }
  }

  if (cleanup) cleanup();
  cleanup = null;
  document.title = `${route ? route.title : "Page not found"} · ConsumerGuard AI`;
  document.body.dataset.page = path.split("/")[1] || "home";

  // A fresh container per visit: slow requests from an old page cannot change the new one.
  const view = h("div", { class: "view" });
  replace(document.getElementById("main"), view);
  if (!route) {
    view.append(notFound());
    renderHeader();
    return;
  }
  cleanup = route.page(view, {
    user: state.user,
    query: new URLSearchParams(location.search),
    navigate,
    signedIn,
    signOut,
    isCurrent: () => view.isConnected,
  }) || null;
  renderHeader();
}

document.addEventListener("click", (event) => {
  closeMenus(event.target);
  const link = event.target.closest("a[href]");
  if (!link || event.defaultPrevented || event.button !== 0) return;
  if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
  if (link.target === "_blank" || link.hasAttribute("download")) return;
  const href = link.getAttribute("href");
  if (!href.startsWith("/") || href.startsWith("//")) return;
  event.preventDefault();
  navigate(href);
  window.scrollTo(0, 0);
  document.getElementById("main").focus({ preventScroll: true });
});

document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") closeMenus(null);
});
window.addEventListener("popstate", render);
document.addEventListener("cg-theme", renderHeader);

async function start() {
  renderHeader();
  renderFooter();
  replace(document.getElementById("main"), h("p", { class: "container section" }, "Loading…"));
  const result = await api.session();
  setUser(result.ok ? result.data.user : null);
  state.ready = true;
  render();
  if (!result.ok) toast(result.error);
}

start();
