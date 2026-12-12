import { Link, useNavigate } from "react-router-dom";

import { api } from "../api.js";
import { PageBanner, useLoad, useTheme, useTitle } from "../components/ui.jsx";
import { useAuth } from "../context/auth.jsx";
import { formatDate, parseTime } from "../lib/format.js";

export default function Account() {
  useTitle("My account");
  const { user, signOut } = useAuth();
  const navigate = useNavigate();
  const [theme, setTheme] = useTheme();
  const conversations = useLoad(() => api.conversations(""));
  const rows = [
    ["Name", user.username],
    ["Email", user.email],
    ["Account type", user.is_admin ? "Administrator" : "Consumer"],
    ["Member since", formatDate(user.created_at)],
    user.last_login && ["Last login", parseTime(user.last_login).toLocaleString("en-IN")],
    ["Saved conversations", conversations.data ? conversations.data.length : conversations.error ? "Unavailable" : "…"],
  ].filter(Boolean);

  return (
    <>
      <PageBanner crumb="My account" title="My account" lead="Your details, appearance and privacy." />
      <div className="container narrow section">
        <section className="card">
          <h2>Profile</h2>
          <table className="details-table">
            <tbody>{rows.map(([label, value]) => <tr key={label}><th scope="row">{label}</th><td>{value}</td></tr>)}</tbody>
          </table>
        </section>
        <section className="card">
          <h2>Appearance</h2>
          <div className="segmented" role="group" aria-label="Theme">
            {[["light", "Light"], ["dark", "Dark"]].map(([value, label]) => (
              <button type="button" key={value} aria-pressed={theme === value} onClick={() => setTheme(value)}>{label}</button>
            ))}
          </div>
        </section>
        <section className="card">
          <h2>Privacy</h2>
          <p>Your conversations are visible only to your account. Administrators can see account details and totals, not what you wrote. You can delete a conversation from the chat history.</p>
          <div className="actions">
            <Link className="btn" to="/assistant">Open the assistant</Link>
            <button type="button" className="btn btn-danger" onClick={async () => { if (await signOut()) navigate("/"); }}>Log out</button>
          </div>
        </section>
      </div>
    </>
  );
}
