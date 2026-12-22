// The public home page of the official website, and its short privacy page.
// The words are in homeText.js, the styles are in home.css.

import { LANGS } from "../i18n.js";
import { HOME_TEXT } from "../homeText.js";
import "../home.css";

export default function Home({ app, page }) {
  const { lang, changeLang, site } = app;
  const text = HOME_TEXT[lang] || HOME_TEXT.en;

  return (
    <div className="home">
      <p className="home-emergency">
        {text.emergency} <a href="tel:108">108</a> <a href="tel:112">112</a>
      </p>

      <header className="home-header">
        <a className="home-logo" href="#/home">GramCare</a>
        <select value={lang} onChange={(e) => changeLang(e.target.value, false)} aria-label="Language">
          {LANGS.map((l) => <option key={l.code} value={l.code}>{l.label}</option>)}
        </select>
      </header>

      {page === "privacy-notice" ? <PrivacyNotice text={text} /> : <Front text={text} site={site} />}

      <footer className="home-footer">
        <a href="#/privacy-notice">{text.privacyLink}</a>
        {site.accounts_ready && <a href="#/login">{text.staff}</a>}
      </footer>
    </div>
  );
}

function Front({ text, site }) {
  return (
    <main className="home-main">
      <section className="home-hero">
        <div>
          <h1>{text.title}</h1>
          <p className="home-intro">{text.intro}</p>
          <p className="home-status"><strong>{text.openingTitle}.</strong> {text.opening}</p>
          {site.demo_url && (
            <>
              <a className="home-button" href={site.demo_url}>{text.tryDemo}</a>
              <p className="home-note">{text.demoNote}</p>
            </>
          )}
        </div>

        {/* One made-up case, from the patient's words to the doctor's answer. */}
        <figure className="home-talk">
          <blockquote className="says-patient"><cite>{text.patient}</cite>{text.patientSays}</blockquote>
          <p className="says-app"><cite>{text.app}</cite>{text.appSays}</p>
          <blockquote className="says-doctor"><cite>{text.doctor}</cite>{text.doctorSays}</blockquote>
          <figcaption>{text.exampleLabel}</figcaption>
        </figure>
      </section>

      <section className="home-section">
        <h2>{text.howTitle}</h2>
        <ol className="home-how">
          {text.how.map(([title, body]) => <li key={title}><h3>{title}</h3><p>{body}</p></li>)}
        </ol>
      </section>

      <section className="home-section home-safe">
        <h2>{text.safeTitle}</h2>
        <ul>{text.safe.map((promise) => <li key={promise}>{promise}</li>)}</ul>
      </section>

      <section className="home-section home-doctors">
        <h2>{text.doctorsTitle}</h2>
        <p>{text.doctors}</p>
        <p>
          {site.contact_email
            ? <>{text.contact} <a href={`mailto:${site.contact_email}`}>{site.contact_email}</a></>
            : text.contactSoon}
        </p>
      </section>
    </main>
  );
}

function PrivacyNotice({ text }) {
  return (
    <main className="home-main home-section">
      <h1>{text.privacyTitle}</h1>
      <ul>{text.privacy.map((line) => <li key={line}>{line}</li>)}</ul>
      <p><a href="#/home">{text.back}</a></p>
    </main>
  );
}
