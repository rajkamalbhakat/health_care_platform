// Sign in, or create a patient / doctor account with the required consents.

import { useState } from "react";
import { api, setToken } from "../api.js";
import { LANGS } from "../i18n.js";

export default function Login({ app, startWith = "login" }) {
  const { t, lang, changeLang, setUser, site } = app;
  const [mode, setMode] = useState(startWith); // "login" | "patient" | "doctor"
  const [form, setForm] = useState({ language: lang, consents: {} });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  // One helper to update any field: set("name")(event)
  const set = (key) => (e) => setForm({ ...form, [key]: e.target.type === "checkbox" ? e.target.checked : e.target.value });
  const setConsent = (key) => (e) => setForm({ ...form, consents: { ...form.consents, [key]: e.target.checked } });

  async function submit(e) {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      const result =
        mode === "login"
          ? await api("/api/auth/login", { method: "POST", body: { phone: form.phone, password: form.password } })
          : await api("/api/auth/register", { method: "POST", body: { ...form, role: mode, language: lang } });
      setToken(result.token);
      setUser(await api("/api/me"));
      window.location.hash = "/";
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  // Fill in a demo account. Online, the password is private, so you type it yourself.
  const demo = (phone, password) => setForm({ ...form, phone, password: site.public_demo ? "" : password });

  return (
    <main>
      <div style={{ textAlign: "center", margin: "1.5rem 0 1rem" }}>
        <div style={{ fontSize: "2.2rem", fontWeight: 800, color: "var(--brand)" }}>
          Gram<span style={{ color: "var(--accent)" }}>Care</span>
        </div>
        <div className="muted">{t("tagline")}</div>
      </div>

      <div className="chips" style={{ justifyContent: "center", marginBottom: "1rem" }}>
        {LANGS.map((l) => (
          <button key={l.code} type="button" className={"chip" + (lang === l.code ? " on" : "")} onClick={() => changeLang(l.code, false)}>
            {l.label}
          </button>
        ))}
      </div>

      <form className="card" onSubmit={submit}>
        {/* The online demo and the official site have no sign-up. */}
        {site.signup_open && (
          <div className="chips" style={{ marginBottom: "0.5rem" }}>
            <button type="button" className={"chip" + (mode === "login" ? " on" : "")} onClick={() => setMode("login")}>{t("login")}</button>
            <button type="button" className={"chip" + (mode === "patient" ? " on" : "")} onClick={() => setMode("patient")}>{t("register")}</button>
            <button type="button" className={"chip" + (mode === "doctor" ? " on" : "")} onClick={() => setMode("doctor")}>Doctor sign-up</button>
          </div>
        )}

        {mode !== "login" && (
          <>
            <label>{t("name")}</label>
            <input required value={form.name || ""} onChange={set("name")} autoComplete="name" />
          </>
        )}
        <label>{t("phone")}</label>
        <input required inputMode="numeric" maxLength={10} value={form.phone || ""} onChange={set("phone")} placeholder="98xxxxxxxx" autoComplete="tel" />
        <label>{t("password")}</label>
        <input required type="password" minLength={8} value={form.password || ""} onChange={set("password")} autoComplete={mode === "login" ? "current-password" : "new-password"} />

        {mode === "patient" && (
          <>
            <div className="row">
              <div style={{ flex: 1 }}><label>{t("dob")}</label><input required type="date" value={form.dob || ""} onChange={set("dob")} /></div>
              <div style={{ flex: 1 }}>
                <label>{t("sex")}</label>
                <select value={form.sex || ""} onChange={set("sex")}>
                  <option value="">-</option>
                  <option value="female">{t("female")}</option>
                  <option value="male">{t("male")}</option>
                  <option value="other">{t("other")}</option>
                </select>
              </div>
            </div>
            <label>{t("guardian")}</label>
            <input value={form.guardian_name || ""} onChange={set("guardian_name")} />
            <div className="row">
              <div style={{ flex: 1 }}><label>{t("village")}</label><input value={form.village || ""} onChange={set("village")} /></div>
              <div style={{ flex: 1 }}><label>{t("district")}</label><input value={form.district || ""} onChange={set("district")} /></div>
            </div>
            <div className="row">
              <div style={{ flex: 1 }}>
                <label>{t("idType")}</label>
                <select value={form.id_type || ""} onChange={set("id_type")}>
                  <option value="">-</option><option>Aadhaar</option><option>Voter ID</option><option>Ration card</option><option>ABHA</option>
                </select>
              </div>
              <div style={{ flex: 1 }}><label>{t("idLast4")}</label><input inputMode="numeric" maxLength={4} value={form.id_last4 || ""} onChange={set("id_last4")} /></div>
            </div>
            <label>{t("allergies")}</label>
            <input value={form.allergies || ""} onChange={set("allergies")} />
            <label>{t("conditions")}</label>
            <input value={form.conditions || ""} onChange={set("conditions")} />
          </>
        )}

        {mode === "doctor" && (
          <>
            <label>RMP registration number</label>
            <input required value={form.rmp_number || ""} onChange={set("rmp_number")} />
            <label>Medical Council (NMC / State)</label>
            <input required value={form.council || ""} onChange={set("council")} />
            <div className="row">
              <div style={{ flex: 1 }}><label>Qualification</label><input value={form.qualification || ""} onChange={set("qualification")} placeholder="MBBS" /></div>
              <div style={{ flex: 1 }}><label>Specialty</label><input value={form.specialty || ""} onChange={set("specialty")} placeholder="General Medicine" /></div>
            </div>
            <p className="muted small">Your registration is checked by our team before you can see patients.</p>
          </>
        )}

        {mode !== "login" && (
          <div style={{ marginTop: "1rem" }}>
            <h3>{t("consentTitle")}</h3>
            <label className="check"><input type="checkbox" checked={!!form.consents.data_processing} onChange={setConsent("data_processing")} />{t("consentData")}</label>
            {mode === "patient" && (
              <>
                <label className="check"><input type="checkbox" checked={!!form.consents.teleconsultation} onChange={setConsent("teleconsultation")} />{t("consentTele")}</label>
                <label className="check"><input type="checkbox" checked={!!form.consents.ai_assessment} onChange={setConsent("ai_assessment")} />{t("consentAI")} <span className="muted">({t("optional")})</span></label>
                <label className="check"><input type="checkbox" checked={!!form.consents.image_ai} onChange={setConsent("image_ai")} />{t("consentImage")} <span className="muted">({t("optional")})</span></label>
              </>
            )}
          </div>
        )}

        {error && <div className="error">{error}</div>}
        <button className="block" style={{ marginTop: "1rem" }} disabled={busy}>
          {mode === "login" ? t("login") : t("register")}
        </button>
      </form>

      {mode === "login" && !site.official_site && (
        <div className="card small">
          <strong>{t("demo")}</strong>
          {site.public_demo && <p>Only these accounts work here. Press one, then type the demo password.</p>}
          <div className="row" style={{ marginTop: "0.5rem" }}>
            <button type="button" className="small secondary" onClick={() => demo("9000000004", "patient-demo-123")}>Patient</button>
            <button type="button" className="small secondary" onClick={() => demo("9000000002", "doctor-demo-123")}>Doctor</button>
            <button type="button" className="small secondary" onClick={() => demo("9000000001", "admin-demo-123")}>Admin</button>
          </div>
        </div>
      )}
    </main>
  );
}
