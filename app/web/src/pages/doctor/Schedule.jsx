// Doctor: set consultation fees and add free time slots.

import { useEffect, useState } from "react";
import { api, fmtDate } from "../../api.js";

export default function Schedule() {
  const [profile, setProfile] = useState(null);
  const [fees, setFees] = useState({});
  const [start, setStart] = useState("");
  const [count, setCount] = useState(4);
  const [minutes, setMinutes] = useState(15);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const load = () => api("/api/doctor/profile").then((p) => { setProfile(p); setFees({ fee_inr: p.fee_inr, followup_fee_inr: p.followup_fee_inr }); });
  useEffect(() => { load(); }, []);

  async function saveFees() {
    await api("/api/doctor/profile", { method: "PATCH", body: { fee_inr: Number(fees.fee_inr), followup_fee_inr: Number(fees.followup_fee_inr) } });
    setMessage("Fees saved.");
    load();
  }

  async function addSlots() {
    setError("");
    try {
      // The <input type="datetime-local"> value has no timezone; new Date() reads it as local time.
      const r = await api("/api/doctor/slots", { method: "POST", body: { start_at: new Date(start).toISOString(), count: Number(count), minutes: Number(minutes) } });
      setMessage(`${r.created} slots added.`);
      load();
    } catch (e) {
      setError(e.message);
    }
  }

  async function removeSlot(id) {
    await api(`/api/doctor/slots/${id}`, { method: "DELETE" });
    load();
  }

  if (!profile) return <p className="muted">…</p>;

  return (
    <>
      <h1>Schedule & fees</h1>
      <div className="grid2">
        <div className="card">
          <h2 style={{ marginTop: 0 }}>Add free slots</h2>
          <label>Start</label>
          <input type="datetime-local" value={start} onChange={(e) => setStart(e.target.value)} />
          <div className="row">
            <div style={{ flex: 1 }}><label>How many</label><input type="number" min="1" max="24" value={count} onChange={(e) => setCount(e.target.value)} /></div>
            <div style={{ flex: 1 }}><label>Minutes each</label><input type="number" min="5" max="60" value={minutes} onChange={(e) => setMinutes(e.target.value)} /></div>
          </div>
          <button style={{ marginTop: "0.8rem" }} disabled={!start} onClick={addSlots}>Add slots</button>

          <h2>Upcoming slots</h2>
          {profile.slots.length === 0 && <p className="muted small">No slots yet.</p>}
          {profile.slots.map((s) => (
            <div key={s.id} className="row between list-item">
              <span>{fmtDate(s.start_at)} · {s.minutes} min</span>
              {s.booked ? <span className="badge routine">booked</span> : <button className="small ghost" onClick={() => removeSlot(s.id)}>Remove</button>}
            </div>
          ))}
        </div>

        <div className="card">
          <h2 style={{ marginTop: 0 }}>Fees</h2>
          <p className="small muted">Keep fees low for rural patients. Use 0 for free or subsidised follow-ups.</p>
          <label>First consultation (₹)</label>
          <input type="number" min="0" max="5000" value={fees.fee_inr} onChange={(e) => setFees({ ...fees, fee_inr: e.target.value })} />
          <label>Follow-up within 6 months (₹)</label>
          <input type="number" min="0" max="5000" value={fees.followup_fee_inr} onChange={(e) => setFees({ ...fees, followup_fee_inr: e.target.value })} />
          <button style={{ marginTop: "0.8rem" }} onClick={saveFees}>Save fees</button>
          <h2>Registration</h2>
          <p className="small">{profile.qualification} · {profile.specialty}<br />Reg. {profile.rmp_number} · {profile.council}<br />
            {profile.verified ? "✓ Verified" : "⏳ Waiting for verification"}</p>
        </div>
      </div>
      {message && <div className="ok">{message}</div>}
      {error && <div className="error">{error}</div>}
    </>
  );
}
