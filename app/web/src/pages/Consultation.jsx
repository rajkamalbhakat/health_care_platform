// One consultation, for BOTH the patient and the doctor:
//   - join the audio / video call
//   - chat (new messages are checked every few seconds)
//   - the prescription (the doctor also gets the prescription form)

import { useEffect, useRef, useState } from "react";
import { api, fmtDate, fmtDay } from "../api.js";

export default function Consultation({ app, id }) {
  const { t, user, lite } = app;
  const isDoctor = user.role === "doctor";
  const label = (key, english) => (isDoctor ? english : t(key)); // doctor screens are in English
  const [k, setK] = useState(null);
  const [text, setText] = useState("");
  const [error, setError] = useState("");
  const chatBox = useRef(null);

  const load = () => api(`/api/consultations/${id}`).then(setK).catch((e) => setError(e.message));

  useEffect(() => {
    load();
    // "Polling": ask the server for new messages regularly. Slower in low-data mode.
    const timer = setInterval(load, lite ? 15000 : 5000);
    return () => clearInterval(timer);
  }, [id]);

  // Keep the chat scrolled to the newest message.
  useEffect(() => {
    if (chatBox.current) chatBox.current.scrollTop = chatBox.current.scrollHeight;
  }, [k?.messages.length]);

  async function send(e) {
    e.preventDefault();
    if (!text.trim()) return;
    await api(`/api/consultations/${id}/messages`, { method: "POST", body: { body: text } });
    setText("");
    load();
  }

  async function setStatus(status) {
    await api(`/api/consultations/${id}/status`, { method: "POST", body: { status } });
    load();
  }

  if (error) return <div className="error">{error}</div>;
  if (!k) return <p className="muted">…</p>;

  return (
    <>
      <div className="card">
        <div className="row between">
          <div>
            <h1 style={{ marginBottom: "0.2rem" }}>{isDoctor ? k.patient_name : k.doctor_name}</h1>
            <div className="muted small">
              {fmtDate(k.scheduled_at)} · {label(k.mode, k.mode)} · ₹{k.fee_inr} {k.is_followup && "· " + label("followup", "Follow-up")}
            </div>
            {isDoctor && <a className="small" href={`#/case/${k.case_id}`}>Open case #{k.case_id} →</a>}
          </div>
          <span className="badge routine">{label(`status.${k.status}`, k.status)}</span>
        </div>
        {k.call_url && k.status === "booked" && (
          <a className="btn block" style={{ marginTop: "0.8rem" }} href={k.call_url} target="_blank" rel="noreferrer">
            {k.mode === "video" ? "🎥" : "📞"} {label("join", "Join call")}
          </a>
        )}
        {k.status === "booked" && (
          <div className="row" style={{ marginTop: "0.6rem" }}>
            {isDoctor && <button className="secondary small" onClick={() => setStatus("completed")}>✓ Mark completed</button>}
            <button className="ghost small" onClick={() => setStatus("cancelled")}>{label("cancel", "Cancel")}</button>
          </div>
        )}
      </div>

      <div className="card">
        <h2 style={{ marginTop: 0 }}>{label("messages", "Messages")}</h2>
        <div className="chat" ref={chatBox}>
          {k.messages.map((m) => <div key={m.id} className={"bubble" + (m.mine ? " mine" : "")}>{m.body}</div>)}
        </div>
        {k.status !== "cancelled" && (
          <form className="row" onSubmit={send} style={{ marginTop: "0.6rem", flexWrap: "nowrap" }}>
            <input value={text} onChange={(e) => setText(e.target.value)} placeholder={label("typeMsg", "Type a message")} />
            <button>➤</button>
          </form>
        )}
      </div>

      {k.prescriptions.map((rx) => (
        <div key={rx.id} className="card"><PrescriptionCard rx={rx} /><button className="ghost small no-print" onClick={() => window.print()}>🖨 Print</button></div>
      ))}

      {isDoctor && k.status !== "cancelled" && <PrescriptionForm consult={k} onSaved={load} />}
    </>
  );
}

/** A printable prescription with everything TPG 2020 asks for. */
export function PrescriptionCard({ rx }) {
  return (
    <div className="rx">
      <div className="rx-head">
        <div>
          <strong>{rx.doctor.name}</strong>
          <div className="small">{rx.doctor.qualification} · {rx.doctor.specialty}</div>
          <div className="small">Reg. No. <strong>{rx.doctor.rmp_number}</strong> · {rx.doctor.council}</div>
        </div>
        <div className="small" style={{ textAlign: "right" }}>
          {fmtDay(rx.date)}<br />Teleconsultation ({rx.consult_mode}){rx.is_followup ? " · follow-up" : ""}
        </div>
      </div>
      <div className="small">
        <strong>Patient:</strong> {rx.patient.name}, {rx.patient.age} yrs{rx.patient.sex ? `, ${rx.patient.sex}` : ""}
        {rx.patient.guardian_name ? ` · Guardian: ${rx.patient.guardian_name}` : ""}
        {rx.patient.id_type ? ` · ${rx.patient.id_type} xxxx${rx.patient.id_last4 || ""}` : ""}
      </div>
      <p><strong>Diagnosis:</strong> {rx.diagnosis}</p>
      <strong>℞</strong>
      <ol>
        {rx.items.map((i, n) => (
          <li key={n}>
            <strong>{i.name}</strong> <span className={`badge list-${i.list}`}>List {i.list}</span>
            <div className="small">{i.dose} · {i.frequency} · {i.duration}{i.instructions ? ` · ${i.instructions}` : ""}</div>
          </li>
        ))}
      </ol>
      {rx.investigations?.length > 0 && <p className="small"><strong>Investigations:</strong> {rx.investigations.join(", ")}</p>}
      {rx.advice && <p className="small"><strong>Advice:</strong> {rx.advice}</p>}
      {rx.followup_days > 0 && <p className="small"><strong>Follow-up:</strong> after {rx.followup_days} days</p>}
      <p className="muted small" style={{ marginBottom: 0 }}>{rx.footer}</p>
    </div>
  );
}

/** Doctor-only: write a prescription. The server checks the TPG list rules. */
function PrescriptionForm({ consult, onSaved }) {
  const [drugs, setDrugs] = useState([]);
  const [templates, setTemplates] = useState([]);
  const [diagnosis, setDiagnosis] = useState("");
  const [items, setItems] = useState([]);
  const [advice, setAdvice] = useState("");
  const [followup, setFollowup] = useState(0);
  const [problems, setProblems] = useState([]);
  const [error, setError] = useState("");

  useEffect(() => {
    api("/api/drugs").then(setDrugs);
    api("/api/rx-templates").then(setTemplates);
  }, []);

  function useTemplate(id) {
    const tpl = templates.find((x) => x.id === id);
    if (!tpl) return;
    setDiagnosis(tpl.diagnosis);
    setItems(tpl.items.map((i) => ({ ...i, instructions: "" })));
    setAdvice(tpl.advice);
    setFollowup(tpl.followup_days);
  }

  const updateItem = (index, key, value) => setItems(items.map((it, i) => (i === index ? { ...it, [key]: value } : it)));

  // Show the rule a doctor would break BEFORE they press save.
  function warning(drug) {
    if (!drug) return null;
    if (drug.list === "X") return "Prohibited in teleconsultation";
    if (drug.list === "A" && !consult.is_followup && consult.mode !== "video") return "List A: needs a video consult (first visit)";
    if (drug.list === "B" && !consult.is_followup) return "List B: follow-up only";
    return null;
  }

  async function save() {
    setProblems([]);
    setError("");
    try {
      await api(`/api/consultations/${consult.id}/prescription`, {
        method: "POST",
        body: { diagnosis, items, advice, followup_days: Number(followup) || 0 },
      });
      setItems([]);
      setDiagnosis("");
      onSaved();
    } catch (e) {
      setError(e.message);
      setProblems(e.problems || []);
    }
  }

  return (
    <div className="card">
      <h2 style={{ marginTop: 0 }}>Write prescription</h2>
      <label>Quick template</label>
      <select defaultValue="" onChange={(e) => useTemplate(e.target.value)}>
        <option value="">Choose a template…</option>
        {templates.map((tpl) => <option key={tpl.id} value={tpl.id}>{tpl.title}</option>)}
      </select>

      <label>Provisional diagnosis</label>
      <input value={diagnosis} onChange={(e) => setDiagnosis(e.target.value)} />

      <label>Medicines</label>
      {items.map((it, i) => {
        const drug = drugs.find((d) => d.id === it.drug_id);
        return (
          <div key={i} className="card" style={{ background: "#fafbfa" }}>
            <div className="row" style={{ flexWrap: "nowrap" }}>
              <select value={it.drug_id} onChange={(e) => updateItem(i, "drug_id", e.target.value)}>
                {drugs.map((d) => <option key={d.id} value={d.id}>{d.name} (List {d.list})</option>)}
              </select>
              <button type="button" className="ghost small" onClick={() => setItems(items.filter((_, j) => j !== i))}>✕</button>
            </div>
            {warning(drug) && <div className="error small">⚠ {warning(drug)}</div>}
            <div className="row" style={{ marginTop: "0.4rem" }}>
              <input style={{ flex: 1 }} placeholder="Dose" value={it.dose} onChange={(e) => updateItem(i, "dose", e.target.value)} />
              <input style={{ flex: 2 }} placeholder="Frequency" value={it.frequency} onChange={(e) => updateItem(i, "frequency", e.target.value)} />
              <input style={{ flex: 1 }} placeholder="Duration" value={it.duration} onChange={(e) => updateItem(i, "duration", e.target.value)} />
            </div>
          </div>
        );
      })}
      <button type="button" className="secondary small" onClick={() => setItems([...items, { drug_id: drugs[0]?.id, dose: "", frequency: "", duration: "", instructions: "" }])}>
        + Add medicine
      </button>

      <label>Advice</label>
      <textarea style={{ minHeight: 70 }} value={advice} onChange={(e) => setAdvice(e.target.value)} />
      <label>Follow-up after (days)</label>
      <input type="number" min="0" max="180" value={followup} onChange={(e) => setFollowup(e.target.value)} />

      {error && <div className="error">{error}<ul>{problems.map((p, i) => <li key={i}>{p}</li>)}</ul></div>}
      <button className="block" style={{ marginTop: "0.8rem" }} onClick={save} disabled={!diagnosis || items.length === 0}>Sign & issue prescription</button>
    </div>
  );
}
