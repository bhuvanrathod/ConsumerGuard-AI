import { useState } from "react";

import { api } from "../../api.js";
import { LoadState, useLoad } from "../../components/ui.jsx";
import { formatDate } from "../../lib/format.js";

export default function Users() {
  const users = useLoad(api.adminUsers);
  const [term, setTerm] = useState("");
  const needle = term.trim().toLowerCase();
  return (
    <section className="card">
      <div className="toolbar">
        <input type="search" className="grow" value={term} placeholder="Search by name or email" aria-label="Search users"
          onChange={(event) => setTerm(event.target.value)} />
      </div>
      <LoadState source={users}>
        {(list) => {
          const shown = list.filter((u) => !needle || `${u.username} ${u.email}`.toLowerCase().includes(needle));
          return (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>{["Name", "Email", "Role", "Status", "Registered"].map((h) => <th scope="col" key={h}>{h}</th>)}</tr>
                </thead>
                <tbody>
                  {shown.map((u) => (
                    <tr key={u.id}>
                      <td>{u.username}</td>
                      <td>{u.email}</td>
                      <td>{u.is_admin ? "Administrator" : "Consumer"}</td>
                      <td><span className={u.is_active ? "status ok" : "status wait"}>{u.is_active ? "Active" : "Inactive"}</span></td>
                      <td className="nowrap">{formatDate(u.created_at)}</td>
                    </tr>
                  ))}
                  {!shown.length && <tr><td colSpan="5">No users match your search.</td></tr>}
                </tbody>
              </table>
            </div>
          );
        }}
      </LoadState>
    </section>
  );
}
