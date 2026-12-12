import { useEffect } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";

import { Toasts } from "./components/toast.jsx";
import { useAuth } from "./context/auth.jsx";
import SiteLayout from "./layout/SiteLayout.jsx";
import AdminLayout from "./layout/AdminLayout.jsx";
import Home from "./pages/Home.jsx";
import Sources from "./pages/Sources.jsx";
import Guidance from "./pages/Guidance.jsx";
import About from "./pages/About.jsx";
import Account from "./pages/Account.jsx";
import NotFound from "./pages/NotFound.jsx";
import { Login, Signup, AdminLogin } from "./pages/Auth.jsx";
import AssistantPage from "./assistant/AssistantPage.jsx";
import Overview from "./pages/admin/Overview.jsx";
import Documents from "./pages/admin/Documents.jsx";
import Maintenance from "./pages/admin/Maintenance.jsx";
import Diagnostics from "./pages/admin/Diagnostics.jsx";
import Users from "./pages/admin/Users.jsx";

/* Pages for signed-in users. The server enforces access on every request too. */
function Members({ children }) {
  const { user, leaving } = useAuth();
  const location = useLocation();
  if (user) return children;
  const next = encodeURIComponent(location.pathname + location.search);
  return <Navigate to={leaving ? "/" : `/login?next=${next}`} replace />;
}

function Administrators({ children }) {
  const { user } = useAuth();
  return user?.is_admin ? children : <Navigate to="/admin/login" replace />;
}

/* Start each new page at the top, with keyboard focus on its content. */
function PageChange() {
  const { pathname } = useLocation();
  const { settleLeaving } = useAuth();
  useEffect(() => {
    window.scrollTo(0, 0);
    document.getElementById("main")?.focus({ preventScroll: true });
    if (pathname === "/") settleLeaving();
  }, [pathname, settleLeaving]);
  return null;
}

export default function App() {
  const { ready } = useAuth();
  if (!ready) return <p className="boot" role="status">Loading ConsumerGuard AI…</p>;

  return (
    <>
      <PageChange />
      <Routes>
        <Route element={<SiteLayout />}>
          <Route index element={<Home />} />
          <Route path="assistant" element={<Members><AssistantPage /></Members>} />
          <Route path="sources" element={<Sources />} />
          <Route path="guidance" element={<Guidance />} />
          <Route path="about" element={<About />} />
          <Route path="login" element={<Login />} />
          <Route path="signup" element={<Signup />} />
          <Route path="account" element={<Members><Account /></Members>} />
          <Route path="*" element={<NotFound />} />
        </Route>
        <Route path="admin/login" element={<AdminLogin />} />
        <Route path="admin" element={<Administrators><AdminLayout /></Administrators>}>
          <Route index element={<Overview />} />
          <Route path="documents" element={<Documents />} />
          <Route path="maintenance" element={<Maintenance />} />
          <Route path="diagnostics" element={<Diagnostics />} />
          <Route path="users" element={<Users />} />
          <Route path="*" element={<Navigate to="/admin" replace />} />
        </Route>
      </Routes>
      <Toasts />
    </>
  );
}
