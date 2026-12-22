// The doctor's case queue: most urgent first, filter by category.

import { useEffect, useState } from "react";
import { api, fmtDate, go } from "../../api.js";

const CATEGORIES = ["dermatological", "respiratory", "gastrointestinal", "fever_infection", "musculoskeletal", "cardiovascular",
  "neurological", "maternal_child", "eye_ent", "urinary", "mental_health", "other"];

export default function Queue({ app }) {
  const { user } = app;
  const [rows, setRows] = useState(null);
  const [category, setCategory] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    const load = () => api(`/api/doctor/queue${category ? `?category=${category}` : ""}`).then(setRows).catch((e) => setError(e.message));
    load();
    const timer = setInterval(load, 15000); // refresh every 15 seconds
    return () => clearInterval(timer);
  }, [category]);

  if (user.doctor && !user.doctor.verified)
    return <div className="notice">Your RMP registration ({user.doctor.rmp_number}) is waiting for verification. You will see patients once it is approved.</div>;
  if (error) return <div className="error">{error}</div>;
  if (!rows) return <p className="muted">…</p>;

  const count = (level) => rows.filter((r) => r.triage_level === level).length;

  return (
    <>
      <div className="row between">
        <h1>Case queue</h1>
        <select style={{ width: "auto" }} value={category} onChange={(e) => setCategory(e.target.value)}>
          <option value="">All categories</option>
          {CATEGORIES.map((c) => <option key={c} value={c}>{c.replace("_", " ")}</option>)}
        </select>
      </div>
      <div className="row" style={{ marginBottom: "0.8rem" }}>
        <span className="badge emergency">{count("emergency")} emergency</span>
        <span className="badge urgent">{count("urgent")} urgent</span>
        <span className="badge routine">{count("routine")} routine</span>
        <span className="badge self_care">{count("self_care")} self-care</span>
      </div>
      <div className="card" style={{ padding: 0, overflowX: "auto" }}>
        <table>
          <thead>
            <tr><th>Triage</th><th>Patient</th><th>Category</th><th>Waiting since</th><th>Info</th><th>Status</th></tr>
          </thead>
          <tbody>
            {rows.length === 0 && <tr><td colSpan={6} className="muted">No open cases.</td></tr>}
            {rows.map((r) => (
              <tr key={r.id} className={"click " + (r.triage_level === "emergency" ? "emergency" : "")} onClick={() => go(`/case/${r.id}`)}>
                <td><span className={`badge ${r.triage_level || ""}`}>{r.triage_level || "—"}</span></td>
                <td><strong>{r.patient_name}</strong><div className="small muted">{r.age} yrs {r.sex || ""} · {[r.village, r.district].filter(Boolean).join(", ")}</div></td>
                <td>{r.category?.replace("_", " ") || "—"}</td>
                <td className="small">{fmtDate(r.created_at)}</td>
                <td className="small">
                  {r.red_flags.length > 0 && <div style={{ color: "var(--danger)" }}>🚩 {r.red_flags.map((f) => f.label).join("; ")}</div>}
                  {r.photos > 0 && <span>📷 {r.photos} </span>}
                  {r.pending_tests > 0 && <span>🧪 {r.pending_tests} to review </span>}
                  {r.ai_source === "rules" && <span className="muted">rules-only</span>}
                </td>
                <td className="small">{r.status.replace("_", " ")}{r.mine ? " · mine" : ""}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
