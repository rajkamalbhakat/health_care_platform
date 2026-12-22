// Choose a verified doctor, a time and chat / audio / video, then confirm.

import { useEffect, useState } from "react";
import { api, fmtDate, go } from "../../api.js";

export default function BookDoctor({ app, caseId }) {
  const { t } = app;
  const [doctors, setDoctors] = useState(null);
  const [slot, setSlot] = useState(null); // { doctor, slot }
  const [mode, setMode] = useState("audio");
  const [consent, setConsent] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => { api("/api/doctors").then(setDoctors).catch((e) => setError(e.message)); }, []);

  async function book() {
    setError("");
    try {
      const r = await api("/api/consultations", { method: "POST", body: { case_id: Number(caseId), slot_id: slot.slot.id, mode, consent } });
      go(`/consult/${r.id}`);
    } catch (e) {
      setError(e.message);
    }
  }

  if (!doctors) return <p className="muted">…</p>;

  return (
    <>
      <h1>{t("chooseDoctor")}</h1>
      {doctors.map((d) => {
        const fee = d.is_followup ? d.followup_fee_inr : d.fee_inr;
        return (
          <div key={d.id} className="card">
            <div className="row between">
              <div>
                <strong>{d.name}</strong>
                <div className="small muted">{d.qualification} · {d.specialty}</div>
                <div className="small muted">🗣 {d.languages}</div>
                <div className="small muted">Reg. {d.rmp_number} ({d.council})</div>
              </div>
              <div style={{ textAlign: "right" }}>
                <div style={{ fontSize: "1.3rem", fontWeight: 800 }}>{fee === 0 ? t("free") : `₹${fee}`}</div>
                {d.is_followup && <span className="badge self_care">{t("followup")}</span>}
              </div>
            </div>
            <div className="chips" style={{ marginTop: "0.6rem" }}>
              {d.slots.length === 0 && <span className="muted small">{t("noSlots")}</span>}
              {d.slots.map((s) => (
                <button key={s.id} type="button" className={"chip" + (slot?.slot.id === s.id ? " on" : "")} onClick={() => setSlot({ doctor: d, slot: s })}>
                  {fmtDate(s.start_at)}
                </button>
              ))}
            </div>
          </div>
        );
      })}

      {slot && (
        <div className="card">
          <h2 style={{ marginTop: 0 }}>{t("mode")}</h2>
          <div className="chips">
            {["chat", "audio", "video"].map((m) => (
              <button key={m} type="button" className={"chip" + (mode === m ? " on" : "")} onClick={() => setMode(m)}>
                {{ chat: "💬", audio: "📞", video: "🎥" }[m]} {t(m)}
              </button>
            ))}
          </div>
          <label className="check" style={{ marginTop: "1rem" }}>
            <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} />
            {t("consentConsult")}
          </label>
          {error && <div className="error">{error}</div>}
          <button className="block" style={{ marginTop: "0.8rem" }} disabled={!consent} onClick={book}>
            {t("confirm")} · {slot.doctor.name} · {fmtDate(slot.slot.start_at)}
          </button>
        </div>
      )}
    </>
  );
}
