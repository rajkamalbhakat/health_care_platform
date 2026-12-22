// Patient home: a big "I have a health problem" button, their cases and consultations.

import { useEffect, useState } from "react";
import { api, fmtDate } from "../../api.js";
import { flushQueue } from "../../lib/media.js";
import { sendCase } from "./NewCase.jsx";

export default function PatientHome({ app }) {
  const { t, user } = app;
  const [cases, setCases] = useState(null);
  const [consults, setConsults] = useState([]);
  const [synced, setSynced] = useState(0);

  async function load() {
    setCases(await api("/api/cases"));
    setConsults(await api("/api/consultations"));
  }

  useEffect(() => {
    load();
    // Send any cases that were saved while offline.
    const trySync = () => flushQueue(sendCase).then((n) => { if (n) { setSynced(n); load(); } });
    trySync();
    window.addEventListener("online", trySync);
    return () => window.removeEventListener("online", trySync);
  }, []);

  const upcoming = consults.filter((k) => k.status === "booked");

  return (
    <>
      <h1>🙏 {user.name}</h1>
      <a className="big-action" href="#/new">🩺 {t("newProblem")}</a>
      {synced > 0 && <div className="ok">✓ {synced} saved case(s) sent.</div>}

      {upcoming.length > 0 && (
        <div className="card">
          <h2 style={{ marginTop: 0 }}>{t("consults")}</h2>
          {upcoming.map((k) => (
            <a key={k.id} className="list-item" href={`#/consult/${k.id}`}>
              <div className="row between">
                <strong>{k.doctor_name}</strong>
                <span className="badge routine">{t(k.mode)}</span>
              </div>
              <div className="muted small">{fmtDate(k.scheduled_at)} · ₹{k.fee_inr}</div>
            </a>
          ))}
        </div>
      )}

      <div className="card">
        <h2 style={{ marginTop: 0 }}>{t("myCases")}</h2>
        {cases === null && <p className="muted">…</p>}
        {cases?.length === 0 && <p className="muted">{t("noCases")}</p>}
        {cases?.map((c) => (
          <a key={c.id} className="list-item" href={`#/case/${c.id}`}>
            <div className="row between">
              <strong>{(c.symptoms || (c.details?.areas || []).map((a) => t(`areas.${a}`)).join(", ") || "—").slice(0, 60)}</strong>
              <span className={`badge ${c.status === "emergency" ? "emergency" : "routine"}`}>{t(`status.${c.status}`)}</span>
            </div>
            <div className="muted small">{fmtDate(c.created_at)}</div>
          </a>
        ))}
      </div>
    </>
  );
}
