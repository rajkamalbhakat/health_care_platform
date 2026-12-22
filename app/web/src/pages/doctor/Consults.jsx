// Doctor: list of consultations, upcoming first, with follow-ups that are due.

import { useEffect, useState } from "react";
import { api, fmtDate, fmtDay, go } from "../../api.js";

export default function DoctorConsults() {
  const [rows, setRows] = useState(null);
  useEffect(() => { api("/api/consultations").then(setRows); }, []);
  if (!rows) return <p className="muted">…</p>;

  const followups = rows.filter((k) => k.followup_due);

  return (
    <>
      <h1>Consultations</h1>
      <div className="card" style={{ padding: 0, overflowX: "auto" }}>
        <table>
          <thead><tr><th>When</th><th>Patient</th><th>Mode</th><th>Fee</th><th>Status</th><th>℞</th></tr></thead>
          <tbody>
            {rows.length === 0 && <tr><td colSpan={6} className="muted">No consultations yet.</td></tr>}
            {rows.map((k) => (
              <tr key={k.id} className="click" onClick={() => go(`/consult/${k.id}`)}>
                <td>{fmtDate(k.scheduled_at)}</td>
                <td><strong>{k.patient_name}</strong> <span className={`badge ${k.triage_level || ""}`}>{k.triage_level}</span></td>
                <td>{k.mode}{k.is_followup ? " · follow-up" : ""}</td>
                <td>₹{k.fee_inr}</td>
                <td>{k.status}</td>
                <td>{k.has_prescription ? "✓" : ""}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <h2>Follow-ups due</h2>
      <div className="card">
        {followups.length === 0 && <p className="muted small">None.</p>}
        {followups.map((k) => <div key={k.id} className="small">{fmtDay(k.followup_due)} · {k.patient_name}</div>)}
      </div>
    </>
  );
}
