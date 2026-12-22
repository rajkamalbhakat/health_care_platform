// Admin: verify doctors' RMP registration and read the audit log.

import { useEffect, useState } from "react";
import { api, fmtDate } from "../api.js";

export default function Admin() {
  const [doctors, setDoctors] = useState([]);
  const [log, setLog] = useState([]);

  const load = () => {
    api("/api/admin/doctors").then(setDoctors);
    api("/api/admin/audit").then(setLog);
  };
  useEffect(() => { load(); }, []);

  async function verify(id, verified) {
    await api(`/api/admin/doctors/${id}/verify`, { method: "POST", body: { verified } });
    load();
  }

  return (
    <>
      <h1>Doctor verification</h1>
      <p className="muted small">Check each registration number on the NMC Indian Medical Register or the State Medical Council website before approving.</p>
      <div className="card" style={{ padding: 0, overflowX: "auto" }}>
        <table>
          <thead><tr><th>Doctor</th><th>Registration</th><th>Signed up</th><th>Status</th><th></th></tr></thead>
          <tbody>
            {doctors.map((d) => (
              <tr key={d.id}>
                <td><strong>{d.name}</strong><div className="small muted">{d.qualification} · {d.specialty} · {d.phone}</div></td>
                <td>{d.rmp_number}<div className="small muted">{d.council}</div></td>
                <td className="small">{fmtDate(d.created_at)}</td>
                <td>{d.verified ? <span className="badge self_care">verified</span> : <span className="badge urgent">pending</span>}</td>
                <td>{d.verified
                  ? <button className="small ghost" onClick={() => verify(d.id, false)}>Revoke</button>
                  : <button className="small" onClick={() => verify(d.id, true)}>Approve</button>}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <h2>Audit log (latest 200)</h2>
      <div className="card" style={{ padding: 0, overflowX: "auto", maxHeight: 420 }}>
        <table>
          <thead><tr><th>Time</th><th>User</th><th>Action</th><th>Target</th></tr></thead>
          <tbody>
            {log.map((r) => <tr key={r.id}><td className="small">{fmtDate(r.created_at)}</td><td>{r.user_id ?? "—"}</td><td>{r.action}</td><td className="small">{r.target}</td></tr>)}
          </tbody>
        </table>
      </div>
    </>
  );
}
