/* The public website frame: information bar, header with navigation, footer. */

import { useEffect, useState, useSyncExternalStore } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { ChevronDown, Menu, Phone, X } from "lucide-react";

import { getState, subscribe } from "../assistant/store.js";
import { DISCLAIMER, Dropdown, ThemeToggle } from "../components/ui.jsx";
import { AFFAIRS_URL, HELPLINE_URL } from "../content.js";
import { useAuth } from "../context/auth.jsx";

export function Brand({ suffix }) {
  return (
    <Link className="brand" to={suffix ? "/admin" : "/"}>
      <img src="/assets/logo.svg" alt="" width="34" height="34" />
      <span className="brand-name">ConsumerGuard <b>{suffix || "AI"}</b></span>
    </Link>
  );
}

const External = ({ href, children }) => (
  <a href={href} target="_blank" rel="noopener noreferrer">{children}</a>
);

function TopBar() {
  return (
    <div className="top-bar">
      <div className="container top-bar-row">
        <p>Educational information on Indian consumer law</p>
        <p className="top-bar-links">
          <a href="tel:1915"><Phone aria-hidden="true" /> National Consumer Helpline 1915</a>
          <External href={HELPLINE_URL}>consumerhelpline.gov.in</External>
        </p>
      </div>
    </div>
  );
}

function AccountMenu() {
  const { user, signOut } = useAuth();
  const navigate = useNavigate();
  if (!user) {
    return (
      <div className="auth-links">
        <Link className="btn btn-quiet" to="/login">Log in</Link>
        <Link className="btn btn-primary" to="/signup">Sign up</Link>
      </div>
    );
  }
  return (
    <Dropdown
      className="account-button" panelClass="account-panel"
      trigger={<>
        <span className="avatar" aria-hidden="true">{user.username.charAt(0).toUpperCase()}</span>
        <span className="account-name">{user.username}</span>
        <ChevronDown aria-hidden="true" />
      </>}
    >
      {(close) => (
        <>
          <p className="menu-email">{user.email}</p>
          <Link to="/account" onClick={close}>My account</Link>
          {user.is_admin && <Link to="/admin" onClick={close}>Admin dashboard</Link>}
          <button type="button" onClick={async () => { close(); if (await signOut()) navigate("/"); }}>Log out</button>
        </>
      )}
    </Dropdown>
  );
}

function Header() {
  const { user } = useAuth();
  const { pathname } = useLocation();
  const { activeId } = useSyncExternalStore(subscribe, getState);
  const [open, setOpen] = useState(false);
  useEffect(() => setOpen(false), [pathname]);

  const links = [
    ["/", "Home"],
    [activeId ? `/assistant?c=${activeId}` : "/assistant", "AI Assistant"],
    ["/sources", "Legal Sources"],
    ["/guidance", "Complaint Guidance"],
    ["/about", "About"],
  ];
  return (
    <header className={open ? "site-header nav-open" : "site-header"} id="site-header">
      <div className="container header-row">
        <Brand />
        <nav className="main-nav" id="main-nav" aria-label="Main">
          {links.map(([to, label]) => (
            <NavLink key={label} to={to} end={to === "/"} onClick={() => setOpen(false)}>{label}</NavLink>
          ))}
          {!user && <>
            <Link className="narrow-only" to="/login">Log in</Link>
            <Link className="tiny-only" to="/signup">Sign up</Link>
          </>}
        </nav>
        <div className="header-actions">
          <ThemeToggle />
          <AccountMenu />
          <button type="button" className="nav-toggle" aria-controls="main-nav" aria-expanded={open}
            aria-label="Menu" onClick={() => setOpen(!open)}>
            {open ? <X aria-hidden="true" /> : <Menu aria-hidden="true" />}
          </button>
        </div>
      </div>
    </header>
  );
}

function Footer() {
  const { user } = useAuth();
  const account = !user
    ? [["/login", "Log in"], ["/signup", "Sign up"], ["/admin/login", "Admin login"]]
    : [["/account", "My account"], ["/assistant", "My conversations"],
      user.is_admin ? ["/admin", "Admin dashboard"] : ["/admin/login", "Admin login"]];
  return (
    <footer className="site-footer" id="site-footer">
      <div className="container footer-grid">
        <div className="footer-about">
          <Brand />
          <p>Helping consumers in India understand their rights and prepare complaints.</p>
          <p className="footer-help">National Consumer Helpline <a href="tel:1915">1915</a></p>
        </div>
        <div>
          <h2>Explore</h2>
          <ul>
            <li><Link to="/assistant">AI Complaint Assistant</Link></li>
            <li><Link to="/sources">Legal Sources</Link></li>
            <li><Link to="/guidance">Complaint Guidance</Link></li>
            <li><Link to="/about">About</Link></li>
          </ul>
        </div>
        <div>
          <h2>Account</h2>
          <ul>{account.map(([to, label]) => <li key={label}><Link to={to}>{label}</Link></li>)}</ul>
        </div>
        <div>
          <h2>Official help</h2>
          <ul>
            <li><External href={HELPLINE_URL}>National Consumer Helpline</External></li>
            <li><External href={AFFAIRS_URL}>Department of Consumer Affairs</External></li>
          </ul>
        </div>
      </div>
      <div className="container footer-bottom">
        <p>{DISCLAIMER}</p>
        <p>© {new Date().getFullYear()} ConsumerGuard AI</p>
      </div>
    </footer>
  );
}

export default function SiteLayout() {
  const { pathname } = useLocation();
  const app = pathname.startsWith("/assistant"); // the chat screen uses the full height
  return (
    <div className="site">
      <a className="skip-link" href="#main">Skip to content</a>
      {!app && <TopBar />}
      <Header />
      <main id="main" tabIndex={-1}>
        <div className="view" key={pathname}><Outlet /></div>
      </main>
      <Footer />
    </div>
  );
}
