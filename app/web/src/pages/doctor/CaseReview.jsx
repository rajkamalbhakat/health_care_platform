// Doctor's view of one case: patient details, photos, AI summary and
// differential, test approval, notes and history.

import { useEffect, useState } from "react";
import { api, fmtDate, fmtDay } from "../../api.js";
import { PrivateImage } from "../patient/CaseView.jsx";

// Shown on the case summary, so the doctor knows who wrote it.
const AI_NAMES = { claude: "Claude", local: "Local AI model: check carefully" };

export default function CaseReview({ app, caseId }) {
  const [c, setCase] = useState(null);
  const [notes, setNotes] = useState("");
  const [newTest, setNewTest] = useState("");
  const [saved, setSaved] = useState("");
  const [error, setError] = useState("");

  const load = () =>
    api(`/api/doctor/cases/${caseId}`)
      .then((data) => { setCase(data); setNotes(data.doctor_notes || ""); })
      .catch((e) => setError(e.message));
  useEffect(() => { load(); }, [caseId]);

  async function decide(testId, action) {
    let name;
    if (action === "modify") {
      name = window.prompt("New test name:", c.tests.find((x) => x.id === testId).name);
      if (!name) return;
    }
    await api(`/api/doctor/tests/${testId}`, { method: "POST", body: { action, name } });
    load();
  }

  async function addTest() {
    await api(`/api/doctor/cases/${caseId}/tests`, { method: "POST", body: { name: newTest } });
    setNewTest("");
    load();
  }

  async function saveNotes() {
    await api(`/api/doctor/cases/${caseId}/notes`, { method: "POST", body: { notes } });
    setSaved("Saved");
    setTimeout(() => setSaved(""), 1500);
  }

  async function closeCase() {
    await api(`/api/doctor/cases/${caseId}/close`, { method: "POST" });
    load();
  }

  if (error) return <div className="error">{error}</div>;
  if (!c) return <p className="muted">…</p>;

  const ai = c.ai;
  const p = c.patient;
  const photos = c.files.filter((f) => f.kind === "photo");
  const voice = c.files.find((f) => f.kind === "voice");

  return (
    <>
      <div className="row between">
        <h1>Case #{c.id}: {p.name}</h1>
        <div className="row">
          <span className={`badge ${c.triage_level || ""}`}>{c.triage_level || "—"}</span>
          <span className="badge">{c.status.replace("_", " ")}</span>
        </div>
      </div>

      {c.red_flags.length > 0 && (
        <div className="error">
          <strong>🚩 Red flags: patient was told to seek emergency care (108/112).</strong>
          <ul>{c.red_flags.map((f, i) => <li key={i}>{f.label} <span className="small">({f.matched})</span></li>)}</ul>
          Call the patient now: <a href={`tel:${p.phone}`}>{p.phone}</a>
        </div>
      )}

      <div className="grid2">
        <div>
          <div className="card">
            <h2 style={{ marginTop: 0 }}>Patient</h2>
            <div>{p.age} yrs · {p.sex || "—"} · speaks {p.language} · {p.location || "—"}</div>
            <div className="small muted">
              ID: {p.id_type || "—"} {p.id_last4 ? `xxxx${p.id_last4}` : ""} {p.guardian_name ? `· Guardian: ${p.guardian_name}` : ""} · 📞 {p.phone}
            </div>
            <div style={{ marginTop: "0.4rem" }}><strong>Allergies:</strong> {p.allergies || "none reported"}</div>
            <div><strong>Conditions:</strong> {p.conditions || "none reported"}</div>
          </div>

          <div className="card">
            <h2 style={{ marginTop: 0 }}>Patient's own words</h2>
            <p style={{ whiteSpace: "pre-wrap" }}>{c.symptoms || "—"}</p>
            <div className="small muted">
              Areas: {(c.details?.areas || []).join(", ") || "—"} · Duration: {c.details?.duration_days ?? "?"} days · Severity: {c.details?.severity || "?"}
            </div>
            {voice && <VoiceNote id={voice.id} />}
            {photos.length > 0 && (
              <>
                <h3>Photos (click to enlarge)</h3>
                <div className="photos big">{photos.map((f) => <PrivateImage key={f.id} id={f.id} big />)}</div>
              </>
            )}
          </div>

          {ai && (
            <div className="card">
              <div className="row between">
                <h2 style={{ marginTop: 0 }}>AI case summary</h2>
                <span className="badge">{AI_NAMES[c.ai_source] || "rule engine"}</span>
              </div>
              <dl className="small">
                <dt><strong>Chief complaint</strong></dt><dd>{ai.doctor_summary.chief_complaint}</dd>
                <dt><strong>HPI</strong></dt><dd>{ai.doctor_summary.history_of_present_illness}</dd>
                <dt><strong>Relevant history</strong></dt><dd>{ai.doctor_summary.relevant_history}</dd>
                <dt><strong>Red flags screened</strong></dt><dd>{ai.doctor_summary.red_flags_screened}</dd>
                <dt><strong>Missing information</strong></dt><dd>{ai.doctor_summary.missing_information}</dd>
              </dl>
              <h3>Differential (for clinical correlation)</h3>
              <ul>
                {ai.possible_conditions.map((x, i) => (
                  <li key={i}><strong>{x.name}</strong> <span className="badge">{x.likelihood}</span><div className="small muted">{x.rationale}</div></li>
                ))}
              </ul>
              {ai.image_findings.images_provided && (
                <>
                  <h3>Photo analysis</h3>
                  <p className="small">{ai.image_findings.observations || "—"}</p>
                  <p className="small muted">
                    In scope: {ai.image_findings.in_validated_scope ? "yes" : "no"} · confidence {ai.image_findings.confidence.toFixed(2)} ·
                    shown to patient: {ai.image_findings.shown_to_patient ? "yes" : "no"}
                  </p>
                  {ai.image_findings.doctor_note && <p className="notice small">{ai.image_findings.doctor_note}</p>}
                </>
              )}
              <h3>Suggested next steps</h3>
              <ul className="small">{ai.next_steps.map((s, i) => <li key={i}>{s}</li>)}</ul>
              <p className="muted small">{ai.disclaimer}</p>
            </div>
          )}
        </div>

        <div>
          <div className="card">
            <h2 style={{ marginTop: 0 }}>Tests</h2>
            <p className="small muted">AI suggestions need your decision before the patient is told to get them done.</p>
            {c.tests.map((x) => (
              <div key={x.id} className="list-item">
                <div className="row between">
                  <strong>{x.name}</strong>
                  <span className="badge">{x.source === "ai" ? "AI" : "you"} · {x.status.replace("_", " ")}</span>
                </div>
                <div className="small muted">{x.reason}</div>
                {x.status === "pending_review" && (
                  <div className="row" style={{ marginTop: "0.4rem" }}>
                    <button className="small" onClick={() => decide(x.id, "approve")}>✓ Approve</button>
                    <button className="small secondary" onClick={() => decide(x.id, "modify")}>✎ Modify</button>
                    <button className="small ghost" onClick={() => decide(x.id, "reject")}>✕ Reject</button>
                  </div>
                )}
                {x.status === "result_uploaded" &&
                  c.files.filter((f) => f.test_id === x.id).map((f) => <ReportLink key={f.id} id={f.id} />)}
              </div>
            ))}
            <div className="row" style={{ marginTop: "0.5rem", flexWrap: "nowrap" }}>
              <input placeholder="Order another test…" value={newTest} onChange={(e) => setNewTest(e.target.value)} />
              <button className="small" disabled={!newTest.trim()} onClick={addTest}>Add</button>
            </div>
          </div>

          <div className="card">
            <h2 style={{ marginTop: 0 }}>Consultation</h2>
            {c.consultations.length === 0 && <p className="small muted">Not booked yet. The patient books a slot from their app.</p>}
            {c.consultations.map((k) => (
              <a key={k.id} className="list-item" href={`#/consult/${k.id}`}>
                {k.mode} · {fmtDate(k.scheduled_at)} · ₹{k.fee_inr} · {k.status} →
              </a>
            ))}
          </div>

          <div className="card">
            <h2 style={{ marginTop: 0 }}>Private notes</h2>
            <textarea value={notes} onChange={(e) => setNotes(e.target.value)} />
            <div className="row" style={{ marginTop: "0.5rem" }}>
              <button className="small" onClick={saveNotes}>Save notes</button>
              <span className="small muted">{saved}</span>
              <span style={{ flex: 1 }} />
              {c.status !== "closed" && <button className="small ghost" onClick={closeCase}>Close case</button>}
            </div>
          </div>

          <div className="card">
            <h2 style={{ marginTop: 0 }}>History</h2>
            {c.history.cases.length === 0 && c.history.prescriptions.length === 0 && <p className="small muted">First visit on GramCare.</p>}
            {c.history.cases.map((h) => (
              <div key={h.id} className="small">{fmtDay(h.created_at)} · {h.category || "—"} · {h.triage_level || "—"} · {h.status}</div>
            ))}
            {c.history.prescriptions.map((rx, i) => (
              <div key={i} className="small" style={{ marginTop: "0.3rem" }}>
                ℞ {fmtDay(rx.created_at)}: {rx.diagnosis} ({rx.items.map((x) => x.name).join(", ")}) by {rx.doctor.name}
              </div>
            ))}
          </div>
        </div>
      </div>
    </>
  );
}

function VoiceNote({ id }) {
  const [url, setUrl] = useState(null);
  useEffect(() => {
    fetch(`/api/files/${id}`, { headers: { Authorization: `Bearer ${localStorage.getItem("gramcare_token")}` } })
      .then((r) => r.blob()).then((b) => setUrl(URL.createObjectURL(b)));
  }, [id]);
  return url ? <div style={{ marginTop: "0.5rem" }}>🎙 <audio controls src={url} /></div> : null;
}

function ReportLink({ id }) {
  async function open() {
    const r = await fetch(`/api/files/${id}`, { headers: { Authorization: `Bearer ${localStorage.getItem("gramcare_token")}` } });
    window.open(URL.createObjectURL(await r.blob()), "_blank");
  }
  return <button className="small secondary" style={{ marginTop: "0.3rem" }} onClick={open}>📄 View report</button>;
}
