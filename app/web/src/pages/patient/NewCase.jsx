// Report a health problem in 4 simple steps:
//   1. Where is the problem? + emergency questions
//   2. How long, how bad, and a description (typed or spoken)
//   3. Photos (optional, compressed on the phone)
//   4. Check and send
// If there is no network, the case is saved on the phone and sent later.

import { useRef, useState } from "react";
import { api, go } from "../../api.js";
import { LANGS } from "../../i18n.js";
import { canDictate, compressImage, saveForLater, startDictation, VoiceRecorder } from "../../lib/media.js";

const AREAS = ["fever", "skin", "cough", "stomach", "pain", "head", "eye_ear", "urine", "women", "child", "mind", "other"];
const DANGER = ["chest_pain", "breathing", "stroke", "unconscious", "bleeding", "poison_bite", "self_harm"];

/** Build the upload and send it. Also used to send cases saved while offline. */
export async function sendCase(item) {
  const form = new FormData();
  form.set("symptoms", item.symptoms);
  form.set("details", JSON.stringify(item.details));
  form.set("language", item.language);
  for (const p of item.photos) form.append("photos", p, p.name || "photo.jpg");
  if (item.voice) form.append("voice", item.voice, "voice.webm");
  return api("/api/cases", { method: "POST", form });
}

export default function NewCase({ app }) {
  const { t, lang, lite } = app;
  const [step, setStep] = useState(1);
  const [areas, setAreas] = useState([]);
  const [danger, setDanger] = useState([]);
  const [noDanger, setNoDanger] = useState(false);
  const [days, setDays] = useState("");
  const [severity, setSeverity] = useState("");
  const [text, setText] = useState("");
  const [photos, setPhotos] = useState([]);
  const [voice, setVoice] = useState(null);
  const [listening, setListening] = useState(false);
  const [recording, setRecording] = useState(false);
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");
  const stopDictation = useRef(null);
  const recorder = useRef(null);

  const toggle = (list, setList, value) => setList(list.includes(value) ? list.filter((x) => x !== value) : [...list, value]);

  function toggleDictation() {
    if (listening) return stopDictation.current?.();
    const code = LANGS.find((l) => l.code === lang)?.speech || "en-IN";
    setListening(true);
    stopDictation.current = startDictation(code, (said) => setText((old) => (old ? old + " " : "") + said), () => setListening(false));
  }

  async function toggleRecording() {
    try {
      if (recording) {
        setVoice(await recorder.current.stop());
        setRecording(false);
      } else {
        recorder.current = new VoiceRecorder();
        await recorder.current.start();
        setRecording(true);
      }
    } catch {
      setError("Microphone not available.");
    }
  }

  async function addPhotos(e) {
    const files = [...e.target.files].slice(0, 4 - photos.length);
    // Smaller photos in low-data mode.
    const options = lite ? { maxSide: 800, quality: 0.6 } : { maxSide: 1280, quality: 0.7 };
    const small = await Promise.all(files.map((f) => compressImage(f, options).catch(() => f)));
    setPhotos([...photos, ...small]);
    e.target.value = "";
  }

  async function submit() {
    setError("");
    setStatus("sending");
    const item = {
      symptoms: text.trim(),
      details: { areas, red_flags: danger, duration_days: Number(days) || null, severity: severity || null },
      language: lang,
      photos,
      voice,
    };
    try {
      const result = await sendCase(item);
      go(`/case/${result.case.id}`);
    } catch (err) {
      if (err.status) {
        setError(err.message);
        setStatus("");
      } else {
        // No response at all = no network. Save on the phone.
        await saveForLater(item);
        setStatus("offline");
      }
    }
  }

  const canContinue1 = areas.length > 0 && (danger.length > 0 || noDanger);

  return (
    <>
      <div className="steps">{[1, 2, 3, 4].map((n) => <span key={n} className={n <= step ? "done" : ""} />)}</div>

      {step === 1 && (
        <div className="card">
          <h1>{t("step1")}</h1>
          <div className="chips">
            {AREAS.map((a) => (
              <button key={a} type="button" className={"chip" + (areas.includes(a) ? " on" : "")} onClick={() => toggle(areas, setAreas, a)}>
                {t(`areas.${a}`)}
              </button>
            ))}
          </div>
          <h2>{t("dangerTitle")}</h2>
          <div className="chips">
            {DANGER.map((d) => (
              <button key={d} type="button" className={"chip danger" + (danger.includes(d) ? " on" : "")}
                onClick={() => { toggle(danger, setDanger, d); setNoDanger(false); }}>
                {t(`danger.${d}`)}
              </button>
            ))}
            <button type="button" className={"chip" + (noDanger ? " on" : "")} onClick={() => { setNoDanger(!noDanger); setDanger([]); }}>
              ✓ {t("none")}
            </button>
          </div>
          {/* A ticked danger sign goes straight to sending: no need for more questions. */}
          <button className={"block" + (danger.length ? " danger" : "")} style={{ marginTop: "1rem" }} disabled={!canContinue1}
            onClick={() => (danger.length ? submit() : setStep(2))}>
            {danger.length ? "🚨 " + t("send") : t("next")}
          </button>
        </div>
      )}

      {step === 2 && (
        <div className="card">
          <h1>{t("step2")}</h1>
          <label>{t("howLong")}</label>
          <input type="number" inputMode="numeric" min="0" max="365" value={days} onChange={(e) => setDays(e.target.value)} />
          <label>{t("howBad")}</label>
          <div className="chips">
            {["mild", "moderate", "severe"].map((s) => (
              <button key={s} type="button" className={"chip" + (severity === s ? " on" : "")} onClick={() => setSeverity(s)}>{t(s)}</button>
            ))}
          </div>
          <label>{t("describe")}</label>
          <p className="muted small" style={{ margin: "0 0 0.4rem" }}>{t("describeHint")}</p>
          <textarea value={text} onChange={(e) => setText(e.target.value)} />
          <div className="row" style={{ marginTop: "0.5rem" }}>
            {canDictate() && (
              <button type="button" className="secondary" onClick={toggleDictation}>{listening ? "⏹ " + t("stop") : "🎤 " + t("speak")}</button>
            )}
            <button type="button" className="ghost" onClick={toggleRecording}>
              {recording ? "⏹ " + t("recording") : voice ? "✓ " + t("voiceAttached") : "🎙 " + t("recordNote")}
            </button>
          </div>
          <div className="row between" style={{ marginTop: "1rem" }}>
            <button className="ghost" onClick={() => setStep(1)}>{t("back")}</button>
            <button onClick={() => setStep(3)} disabled={!text.trim() && !voice && !severity}>{t("next")}</button>
          </div>
        </div>
      )}

      {step === 3 && (
        <div className="card">
          <h1>{t("step3")}</h1>
          <p className="muted">{t("photoHint")}</p>
          <div className="photos">
            {photos.map((p, i) => <img key={i} src={URL.createObjectURL(p)} alt="" />)}
          </div>
          {photos.length < 4 && (
            <label className="btn secondary" style={{ marginTop: "0.6rem", width: "fit-content" }}>
              📷 {t("addPhoto")}
              <input type="file" accept="image/*" capture="environment" multiple hidden onChange={addPhotos} />
            </label>
          )}
          <div className="row between" style={{ marginTop: "1rem" }}>
            <button className="ghost" onClick={() => setStep(2)}>{t("back")}</button>
            <button onClick={() => setStep(4)}>{t("next")}</button>
          </div>
        </div>
      )}

      {step === 4 && (
        <div className="card">
          <h1>{t("step4")}</h1>
          <p><strong>{areas.map((a) => t(`areas.${a}`)).join(", ")}</strong></p>
          {days && <p>{t("howLong")} {days}</p>}
          {severity && <p>{t("howBad")} {t(severity)}</p>}
          {text && <p style={{ whiteSpace: "pre-wrap" }}>{text}</p>}
          {voice && <p>✓ {t("voiceAttached")}</p>}
          {photos.length > 0 && <p>📷 × {photos.length}</p>}
          <div className="row between" style={{ marginTop: "1rem" }}>
            <button className="ghost" onClick={() => setStep(3)} disabled={status === "sending"}>{t("back")}</button>
            <button onClick={submit} disabled={status === "sending" || status === "offline"}>{t("send")}</button>
          </div>
        </div>
      )}

      {status === "sending" && <div className="notice">⏳ {t("sending")}</div>}
      {status === "offline" && <div className="notice">📴 {t("savedOffline")}</div>}
      {error && <div className="error">{error}</div>}
    </>
  );
}
