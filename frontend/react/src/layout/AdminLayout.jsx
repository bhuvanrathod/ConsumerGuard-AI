/* Administrator dashboard frame: side menu and top bar. */

import { useEffect, useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { ExternalLink, LogOut, Menu, X } from "lucide-react";

import { ThemeToggle, useTitle } from "../components/ui.jsx";
import { useAuth } from "../context/auth.jsx";
import { Brand } from "./SiteLayout.jsx";

const PAGES = [
  ["/admin", "Overview", "Activity and knowledge base at a glance"],
  ["/admin/documents", "Documents", "Legal documents the assistant can cite"],
  ["/admin/maintenance", "Maintenance", "Rebuild the index and download sources"],
  ["/admin/diagnostics", "Retrieval diagnostics", "See which passages a search returns"],
  ["/admin/users", "Users", "Registered accounts"],
];

export default function AdminLayout() {
  const { user, signOut } = useAuth();
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const [, title, lead] = PAGES.find(([path]) => path === pathname.replace(/\/$/, "")) || PAGES[0];
  useTitle(`${title} · Admin`);
  useEffect(() => setOpen(false), [pathname]);

  // The route guard sends a signed-out administrator to the admin login page.
  const logOut = async () => { if (await signOut()) navigate("/admin/login"); };

  return (
    <div className={open ? "admin-shell menu-open" : "admin-shell"}>
      <aside className="admin-menu" aria-label="Administration">
        <div className="admin-brand">
          <Brand suffix="Admin" />
          <button type="button" className="icon-button admin-close" aria-label="Close admin menu" onClick={() => setOpen(false)}>
            <X aria-hidden="true" />
          </button>
        </div>
        <nav aria-label="Admin">
          {PAGES.map(([path, label]) => <NavLink key={path} to={path} end>{label}</NavLink>)}
        </nav>
        <div className="admin-menu-foot">
          <Link to="/"><ExternalLink aria-hidden="true" /> View website</Link>
          <button type="button" onClick={logOut}><LogOut aria-hidden="true" /> Log out</button>
        </div>
      </aside>
      <div className="admin-backdrop" onClick={() => setOpen(false)} />
      <div className="admin-main">
        <header className="admin-top">
          <button type="button" className="icon-button admin-open" aria-label="Admin menu" aria-expanded={open}
            onClick={() => setOpen(true)}>
            <Menu aria-hidden="true" />
          </button>
          <div className="admin-title">
            <h1>{title}</h1>
            <p>{lead}</p>
          </div>
          <ThemeToggle />
          <div className="admin-who">
            <span className="avatar" aria-hidden="true">{user.username.charAt(0).toUpperCase()}</span>
            <span><b>{user.username}</b><small>{user.email}</small></span>
          </div>
        </header>
        <main id="main" tabIndex={-1} className="admin-body">
          <div className="view" key={pathname}><Outlet /></div>
        </main>
        <footer className="admin-foot">© {new Date().getFullYear()} ConsumerGuard AI · Administration</footer>
      </div>
    </div>
  );
}
