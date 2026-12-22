// The patient's medical record: prescriptions, lab reports and past cases.

import { useEffect, useState } from "react";
import { api, fmtDate, fmtDay } from "../../api.js";
import { PrescriptionCard } from "../Consultation.jsx";

export default function History({ app }) {
  const { t } = app;
  const [data, setData] = useState(null);
  useEffect(() => { api("/api/history").then(setData); }, []);
  if (!data) return <p className="muted">…</p>;

  return (
    <>
      <h1>{t("history")}</h1>

      <h2>{t("prescription")}</h2>
      {data.prescriptions.length === 0 && <p className="muted">—</p>}
      {data.prescriptions.map((rx) => <div key={rx.id} className="card"><PrescriptionCard rx={rx} /></div>)}

      <h2>{t("reports")}</h2>
      <div className="card">
        {data.reports.length === 0 && <p className="muted">—</p>}
        {data.reports.map((r) => (
          <a key={r.id} className="list-item" href={`#/case/${r.case_id}`}>
            <strong>{r.test_name}</strong> <span className="muted small">{fmtDay(r.created_at)}</span>
          </a>
        ))}
      </div>

      <h2>{t("myCases")}</h2>
      <div className="card">
        {data.cases.map((c) => (
          <a key={c.id} className="list-item" href={`#/case/${c.id}`}>
            <div className="row between">
              <span>{(c.symptoms || "—").slice(0, 60)}</span>
              <span className="badge">{t(`status.${c.status}`)}</span>
            </div>
            <div className="muted small">{fmtDate(c.created_at)}</div>
          </a>
        ))}
      </div>
    </>
  );
}
