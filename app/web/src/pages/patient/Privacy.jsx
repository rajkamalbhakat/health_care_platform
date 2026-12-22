// Privacy controls (DPDP Act 2023): change consents, see the consent log,
// download all my data, delete my account.

import { useEffect, useState } from "react";
import { api, fmtDate, getToken, setToken } from "../../api.js";

const PURPOSE_KEYS = { data_processing: "consentData", teleconsultation: "consentTele", ai_assessment: "consentAI", image_ai: "consentImage" };

export default function Privacy({ app }) {
  const { t, setUser } = app;
  const [info, setInfo] = useState(null);
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");

  const load = () => api("/api/privacy").then(setInfo);
  useEffect(() => { load(); }, []);

  async function toggle(purpose, granted) {
    await api("/api/privacy/consent", { method: "POST", body: { purpose, granted } });
    load();
  }

  async function download() {
    const res = await fetch("/api/privacy/export", { headers: { Authorization: `Bearer ${getToken()}` } });
    const link = document.createElement("a");
    link.href = URL.createObjectURL(await res.blob());
    link.download = "my-health-record.json";
    link.click();
  }

  async function erase() {
    setError("");
    try {
      await api("/api/privacy/erase", { method: "POST", body: { password } });
      setToken(null);
      setUser(null);
    } catch (e) {
      setError(e.message);
    }
  }

  if (!info) return <p className="muted">…</p>;

  return (
    <>
      <h1>{t("privacy")}</h1>
      <div className="card">
        <h2 style={{ marginTop: 0 }}>{t("consentTitle")}</h2>
        {Object.keys(info.purposes).map((p) => (
          <label key={p} className="check">
            <input type="checkbox" checked={info.current[p]} onChange={(e) => toggle(p, e.target.checked)} />
            {t(PURPOSE_KEYS[p])}
          </label>
        ))}
      </div>

      <div className="card">
        <h2 style={{ marginTop: 0 }}>{t("consentLog")}</h2>
        <table>
          <tbody>
            {info.log.slice(0, 15).map((c, i) => (
              <tr key={i}>
                <td className="small">{fmtDate(c.created_at)}</td>
                <td className="small">{t(PURPOSE_KEYS[c.purpose])}{c.consultation_id ? ` (#${c.consultation_id})` : ""}</td>
                <td className="small">{c.granted ? "✓ " + t("granted") : "✗ " + t("withdrawn")}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="card">
        <button className="secondary block" onClick={download}>⬇ {t("download")}</button>
      </div>

      <div className="card">
        <h2 style={{ marginTop: 0, color: "var(--danger)" }}>{t("erase")}</h2>
        <label>{t("eraseConfirm")}</label>
        <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} />
        {error && <div className="error">{error}</div>}
        <button className="danger block" style={{ marginTop: "0.6rem" }} disabled={!password} onClick={erase}>🗑 {t("erase")}</button>
      </div>
    </>
  );
}
