// The app shell: who is logged in, which language, and which page to show.
//
// Pages are chosen from the part of the address after "#", for example
// "#/case/12" shows case 12. This "hash routing" needs no extra library.

import { useEffect, useState } from "react";
import { api, setToken, getToken, go } from "./api.js";
import { LANGS, makeT } from "./i18n.js";
import Login from "./pages/Login.jsx";
import Home from "./pages/Home.jsx";
import PatientHome from "./pages/patient/Home.jsx";
import NewCase from "./pages/patient/NewCase.jsx";
import CaseView from "./pages/patient/CaseView.jsx";
import BookDoctor from "./pages/patient/BookDoctor.jsx";
import History from "./pages/patient/History.jsx";
import Privacy from "./pages/patient/Privacy.jsx";
import Consultation from "./pages/Consultation.jsx";
import Queue from "./pages/doctor/Queue.jsx";
import CaseReview from "./pages/doctor/CaseReview.jsx";
import Schedule from "./pages/doctor/Schedule.jsx";
import DoctorConsults from "./pages/doctor/Consults.jsx";
import Admin from "./pages/Admin.jsx";

// Vercel shows the website, and passes every /api/ request to the Python server
// on Render (see vercel.json). That server may be asleep, so the home page
// opens at once with these settings, and the real ones follow when it wakes up.
const ON_VERCEL = import.meta.env.VITE_ON_VERCEL === "1";
const WHILE_STARTING = {
  official_site: true,
  accounts_ready: false,
  signup_open: false,
  contact_email: "",
  demo_url: "https://gramcare-demo.onrender.com",
};

/** Read the current address: "#/case/12" -> ["case", "12"] */
function useRoute() {
  const read = () => window.location.hash.replace(/^#\/?/, "").split("/").filter(Boolean);
  const [route, setRoute] = useState(read);
  useEffect(() => {
    const onChange = () => {
      setRoute(read());
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", onChange);
    return () => window.removeEventListener("hashchange", onChange);
  }, []);
  return route;
}

export default function App() {
  const route = useRoute();
  const [user, setUser] = useState(null);
  const [checking, setChecking] = useState(!!getToken());
  const [lang, setLang] = useState(localStorage.getItem("gramcare_lang") || "en");
  const [lite, setLite] = useState(localStorage.getItem("gramcare_lite") === "1");
  const [site, setSite] = useState(ON_VERCEL ? { ...WHILE_STARTING, starting: true } : null); // which kind of site this is (see config.py)
  const t = makeT(lang);

  useEffect(() => {
    document.documentElement.lang = lang;
    if (!ON_VERCEL) {
      api("/api/health").then(setSite).catch(() => setSite({ signup_open: true, accounts_ready: true }));
      return;
    }
    // Ask again every 5 seconds, for about 2 minutes, while the server wakes up.
    let timer;
    const ask = (triesLeft) =>
      api("/api/health").then(setSite).catch(() => {
        if (triesLeft) timer = setTimeout(() => ask(triesLeft - 1), 5000);
        else setSite(WHILE_STARTING);
      });
    ask(24);
    return () => clearTimeout(timer);
  }, []);

  // On page load, if we have a saved token, find out who we are.
  useEffect(() => {
    if (!site || site.starting || user) return;
    if (!getToken()) return setChecking(false);
    api("/api/me")
      .then((me) => {
        setUser(me);
        if (me.language) changeLang(me.language, false);
      })
      // 401 = the login has ended. For other errors, keep it for the next visit.
      .catch((e) => e.status === 401 && setToken(null))
      .finally(() => setChecking(false));
  }, [site]);

  function changeLang(code, save = true) {
    setLang(code);
    localStorage.setItem("gramcare_lang", code);
    document.documentElement.lang = code;
    if (save && getToken()) api("/api/me", { method: "PATCH", body: { language: code } }).catch(() => {});
  }

  function toggleLite() {
    localStorage.setItem("gramcare_lite", lite ? "0" : "1");
    setLite(!lite);
  }

  async function logout() {
    await api("/api/auth/logout", { method: "POST" }).catch(() => {});
    setToken(null);
    setUser(null);
    go("/");
  }

  // Everything pages need, in one object.
  const app = { user, setUser, t, lang, changeLang, lite, site };
  const demoWarning = (site?.public_demo || site?.test_mode) && <div className="demo-warning" role="note">{t("demoWarning")}</div>;

  if (!site) return null;
  if (checking && site.starting) return <main><p role="status">⏳ {t("starting")}</p></main>;
  if (checking) return null;

  // The public pages. On the official site, visitors see the home page first.
  const publicPage = ["home", "privacy-notice"].includes(route[0]);
  const wantsLogin = route[0] === "login" && site.accounts_ready;
  if (publicPage || (site.official_site && !user && !wantsLogin)) return <Home app={app} page={route[0]} />;

  if (!user) return <>{demoWarning}<Login key={route[1]} app={app} startWith={route[1] === "new" && site.signup_open ? "patient" : "login"} /></>;

  const [page, id] = route;
  let content;
  let links;

  if (user.role === "patient") {
    links = [["", t("home")], ["history", t("history")], ["privacy", t("privacy")]];
    if (page === "new") content = <NewCase app={app} />;
    else if (page === "case" && route[2] === "book") content = <BookDoctor app={app} caseId={id} />;
    else if (page === "case") content = <CaseView app={app} caseId={id} />;
    else if (page === "consult") content = <Consultation app={app} id={id} />;
    else if (page === "history") content = <History app={app} />;
    else if (page === "privacy") content = <Privacy app={app} />;
    else content = <PatientHome app={app} />;
  } else if (user.role === "doctor") {
    links = [["", "Case queue"], ["consults", "Consultations"], ["schedule", "Schedule & fees"]];
    if (page === "case") content = <CaseReview app={app} caseId={id} />;
    else if (page === "consult") content = <Consultation app={app} id={id} />;
    else if (page === "consults") content = <DoctorConsults app={app} />;
    else if (page === "schedule") content = <Schedule app={app} />;
    else content = <Queue app={app} />;
  } else {
    links = [["", "Doctor verification"]];
    content = <Admin app={app} />;
  }

  const isPatient = user.role === "patient";
  return (
    <div className={lite ? "lite" : ""}>
      {demoWarning}
      <header className="topbar">
        <a className="logo" href="#/">Gram<span>Care</span></a>
        <span className="spacer" />
        {isPatient && (
          <>
            <select value={lang} onChange={(e) => changeLang(e.target.value)} aria-label={t("language")}>
              {LANGS.map((l) => <option key={l.code} value={l.code}>{l.label}</option>)}
            </select>
            <button onClick={toggleLite} title={t("lite")}>{lite ? "📶 " + t("lite") : "📶"}</button>
          </>
        )}
        <button onClick={logout}>{isPatient ? t("logout") : "Sign out"}</button>
      </header>
      <nav className="nav">
        {links.map(([path, label]) => (
          <a key={path} href={`#/${path}`} className={(route[0] || "") === path ? "active" : ""}>{label}</a>
        ))}
      </nav>
      <main className={isPatient ? "" : "wide"}>{content}</main>
    </div>
  );
}
