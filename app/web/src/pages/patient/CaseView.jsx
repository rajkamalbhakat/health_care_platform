// One case, as the patient sees it:
//   - the emergency screen (if red flags were found), or
//   - the AI guidance, suggested tests (with their approval status), and booking.

import { useEffect, useState } from "react";
import { api, fmtDate } from "../../api.js";

export function EmergencyScreen({ t, redFlags }) {
  const mentalHealth = redFlags.some((f) => f.id === "self_harm");
  return (
    <div className="emergency-box">
      <h1>🚨 {t("emergencyTitle")}</h1>
      <p>{t("emergencyBody")}</p>
      <a href="tel:108">📞 {t("callAmbulance")}</a>
      <a href="tel:112">📞 {t("callEmergency")}</a>
      {mentalHealth && <a href="tel:14416">📞 {t("callMental")}</a>}
      {redFlags.length > 0 && (
        <>
          <h3 style={{ color: "#fff", marginTop: "1rem" }}>{t("whatWeFound")}</h3>
          <ul>{redFlags.map((f, i) => <li key={i}>{f.label}</li>)}</ul>
        </>
      )}
    </div>
  );
}

export default function CaseView({ app, caseId }) {
  const { t } = app;
  const [c, setCase] = useState(null);
  const [error, setError] = useState("");

  const load = () => api(`/api/cases/${caseId}`).then(setCase).catch((e) => setError(e.message));
  useEffect(() => { load(); }, [caseId]);

  async function uploadReport(testId, file) {
    const form = new FormData();
    form.append("report", file);
    try {
      await api(`/api/tests/${testId}/result`, { method: "POST", form });
      load();
    } catch (e) {
      setError(e.message);
    }
  }

  if (error) return <div className="error">{error}</div>;
  if (!c) return <p className="muted">…</p>;

  const a = c.assessment;
  const testLabel = { pending_review: t("testPending"), approved: t("testApproved"), result_uploaded: t("testResult") };

  return (
    <>
      {c.status === "emergency" && <EmergencyScreen t={t} redFlags={c.red_flags} />}

      <div className="card">
        <div className="row between">
          <span className="muted small">{fmtDate(c.created_at)}</span>
          <span className={`badge ${c.status === "emergency" ? "emergency" : "routine"}`}>{t(`status.${c.status}`)}</span>
        </div>
        {c.symptoms && <p style={{ whiteSpace: "pre-wrap" }}>{c.symptoms}</p>}
        <div className="photos">
          {c.files.filter((f) => f.kind === "photo").map((f) => <PrivateImage key={f.id} id={f.id} />)}
        </div>
      </div>

      {a && (
        <div className="card">
          <h2 style={{ marginTop: 0 }}>{t("assessment")}</h2>
          {a.source === "rules" && <p className="badge">{t("aiOffline")}</p>}
          <p style={{ fontSize: "1.05rem" }}>{a.patient_message}</p>

          <h3>{t("nextSteps")}</h3>
          <ol>{a.patient_next_steps.map((s, i) => <li key={i}>{s}</li>)}</ol>

          {a.possible_conditions.length > 0 && (
            <>
              <h3>{t("possible")}</h3>
              <ul>{a.possible_conditions.map((p, i) => <li key={i}>{p.name} <span className="muted small">({t(`likelihood.${p.likelihood}`)})</span></li>)}</ul>
            </>
          )}
          {a.image_observations && <p>📷 {a.image_observations}</p>}
          {a.photo_needs_doctor && <p className="muted">📷 {t("photoReview")}</p>}
          <p className="notice small">{t("disclaimer")}</p>
        </div>
      )}

      {c.tests.length > 0 && (
        <div className="card">
          <h2 style={{ marginTop: 0 }}>{t("tests")}</h2>
          {c.tests.map((test) => (
            <div key={test.id} className="list-item">
              <strong>{test.name}</strong>
              <div className="small muted">{test.reason}</div>
              <div className="small" style={{ color: test.status === "pending_review" ? "var(--muted)" : "var(--ok)" }}>
                {test.status === "pending_review" ? "⏳ " : "✓ "}{testLabel[test.status]}
              </div>
              {test.doctor_note && <div className="small">👩‍⚕️ {test.doctor_note}</div>}
              {test.status === "approved" && (
                <label className="btn small secondary" style={{ width: "fit-content", marginTop: "0.4rem" }}>
                  ⬆ {t("uploadReport")}
                  <input type="file" accept="image/*,application/pdf" hidden onChange={(e) => e.target.files[0] && uploadReport(test.id, e.target.files[0])} />
                </label>
              )}
            </div>
          ))}
        </div>
      )}

      {c.consultations.map((k) => (
        <a key={k.id} className="card list-item" href={`#/consult/${k.id}`} style={{ display: "block" }}>
          <strong>{k.doctor_name}</strong> · {t(k.mode)} · {fmtDate(k.scheduled_at)}
          <span className="badge routine" style={{ marginLeft: "0.5rem" }}>{t(`status.${k.status}`)}</span>
        </a>
      ))}

      {c.status !== "closed" && !c.consultations.some((k) => k.status === "booked") && (
        <a className="btn block" href={`#/case/${c.id}/book`}>👩‍⚕️ {t("bookDoctor")}</a>
      )}
    </>
  );
}

/** Images need the login token, so we fetch them ourselves instead of using <img src="/api/...">. */
export function PrivateImage({ id, big = false }) {
  const [url, setUrl] = useState(null);
  useEffect(() => {
    let objectUrl;
    fetch(`/api/files/${id}`, { headers: { Authorization: `Bearer ${localStorage.getItem("gramcare_token")}` } })
      .then((r) => r.blob())
      .then((b) => setUrl((objectUrl = URL.createObjectURL(b))));
    return () => objectUrl && URL.revokeObjectURL(objectUrl);
  }, [id]);
  if (!url) return null;
  return big ? <a href={url} target="_blank" rel="noreferrer"><img src={url} alt="" /></a> : <img src={url} alt="" />;
}
