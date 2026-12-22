# GramCare: AI-assisted rural telemedicine

A working first version of the platform described in `AI_Remote_Healthcare_Platform.pdf`.

- **Patient app** (mobile-first website) in English, Hindi, Bengali, Tamil and Telugu. Patients report problems with guided questions, typing, voice and photos, see guidance, book a doctor, chat or call, and keep their records.
- **Doctor portal**: a case queue sorted by urgency, AI case summaries, approve/modify/reject tests, prescriptions with the TPG 2020 drug-list checks, fees and time slots.
- **Admin**: verify doctors' RMP registration, read the audit log.
- **Safety**: an emergency red-flag gate before any AI runs, doctor approval for every AI test, photo analysis limited to skin with a confidence threshold, only verified doctors can prescribe, health data encrypted, consent logs, data export and account deletion.

> ⚠️ This is a prototype for learning and demos. It is **not** ready for real patients: see "Before real patients" at the end.

---

## 1. Run it on Windows

You need **Python 3.12+**. Node.js is only needed if you change the website (step 4).

In PowerShell, from the project folder (`F:\projects\AI_remote_health_carePlatform`):

```powershell
.venv\Scripts\activate
pip install -r app\backend\requirements.txt
cd app\backend
$env:AI_MODE = "rules"          # no API key yet: use the simple offline rules
uvicorn gramcare.main:app --reload
```

Open **http://localhost:8000** in your browser.
Open **http://localhost:8000/docs** to see and try every API endpoint.

### Demo accounts (password shown after the number)

| Role    | Mobile     | Password          |
|---------|------------|-------------------|
| Patient | 9000000004 | patient-demo-123  |
| Doctor  | 9000000002 | doctor-demo-123   |
| Doctor  | 9000000003 | doctor-demo-123   |
| Admin   | 9000000001 | admin-demo-123    |

The login page also has buttons that fill these in. Try it with two browser windows: one as the patient, one as the doctor.

**Try an emergency:** report a problem and tick "Chest pain", or type `सीने में दर्द`. The app skips the AI and shows the 108/112 screen.

## 2. Turn on the real AI (Claude)

1. Get an API key at https://console.anthropic.com (this is separate from a claude.ai account).
2. In PowerShell, before starting the server:
   ```powershell
   $env:ANTHROPIC_API_KEY = "sk-ant-..."
   Remove-Item Env:AI_MODE         # or: $env:AI_MODE = "claude"
   uvicorn gramcare.main:app --reload
   ```
Never put the key in a file that goes to GitHub. If the AI call fails for any reason, the app falls back to the offline rules automatically and labels the result "rule engine".

### Or: a free AI model on your own laptop (no key)

[Ollama](https://ollama.com) runs open models on your computer. Patient data does not leave it.

1. Install Ollama, then download the model once (about 3.4 GB): `ollama pull qwen3.5:4b`
2. Before starting the server:
   ```powershell
   $env:AI_MODE = "local"
   uvicorn gramcare.main:app --reload
   ```

A small model makes more mistakes than Claude, so the app trusts it less: its ideas go only to the doctor, the patient sees fixed translated text, and it can raise the urgency but never lower it. Use it with made-up patients only.

## 3. Run the tests

```powershell
cd app\backend
python -m pytest
```
They cover the red-flag gate in 5 languages, the prescription rules, login and access control, encryption, the full patient → doctor → prescription flow, and data export and deletion.

## 4. Change the website (optional)

Install Node.js 20+ from nodejs.org, then in a **second** terminal:

```powershell
cd app\web
npm install
npm run dev        # opens a live-reloading site on http://localhost:5173 (talks to the backend on 8000)
npm run build      # makes app\web\dist, which the backend serves on port 8000
```

## 5. Settings (environment variables)

| Name | Default | What it does |
|---|---|---|
| `AI_MODE` | `claude` | `claude` = use Claude; `local` = free model on this computer; `rules` = offline keyword rules only |
| `ANTHROPIC_API_KEY` | (none) | Your Claude API key |
| `CLAUDE_MODEL` | `claude-opus-5-5` | Which Claude model to use |
| `CLAUDE_EFFORT` | `medium` | How hard the AI thinks: `low` / `medium` / `high` |
| `LOCAL_MODEL` | `qwen3.5:4b` | Which Ollama model to use when `AI_MODE` is `local` |
| `LOCAL_TIMEOUT_SECONDS` | `180` | How long to wait for the local model before using the rules |
| `IMAGE_CONFIDENCE_THRESHOLD` | `0.7` | Photo findings below this are not shown to the patient |
| `DATA_KEY` | dev key in `data/` | 64 hex characters used to encrypt health data. **Set this in production and keep it secret** |
| `DATABASE_URL` | SQLite in `app/backend/data/` | Use PostgreSQL in production |
| `PUBLIC_DEMO` | `0` | `1` = online demo: no sign-up, a warning on every page, and `DEMO_PASSWORD` for the demo accounts |
| `DEMO_PASSWORD` | (none) | The private password for the online demo accounts |
| `OFFICIAL_SITE` | `0` | `1` = official website: public home page, no demo accounts, sign-up closed |
| `SIGNUP_OPEN` | `1`, or `0` on the official site | Can new people create accounts? |
| `SEED_DEMO` | `1` | `0` = don't create the demo accounts |

To start fresh, stop the server and delete the `app\backend\data` folder.

## 6. Put a demo online

`render.yaml` and `app/Dockerfile` are ready for [Render](https://render.com), which has a free plan.

1. Sign in to Render with GitHub and choose **New > Blueprint**.
2. Pick this repository and press **Deploy Blueprint**.
3. When it is live, open the service, then **Environment**, and copy `DEMO_PASSWORD`. Every demo account uses it online.

If you change `DEMO_PASSWORD`, use at least 12 characters, or the demo will not start.

What to expect on the free plan: the app sleeps after 15 minutes without visitors and takes about a minute to wake up, and its data is wiped each time. That suits a demo, but not real use. The online demo uses the keyword rules, because the local model lives on your laptop. Sign-up is turned off.

## 7. The official website

The official site has three parts:

| Part | Where | What it does |
|---|---|---|
| Website | [Vercel](https://vercel.com) (`vercel.json`) | Shows the pages. Opens fast and never sleeps |
| Python app | [Render](https://render.com) (`gramcare` in `render.yaml`) | Sign-in, cases, doctors, prescriptions. Vercel passes every `/api/...` request to it |
| Database | PostgreSQL on Render (`gramcare-db` in `render.yaml`) | Keeps the data when Render restarts |

`render.yaml` sets up the database and the private settings for you. To see them on Render, open `gramcare`, then **Environment**:

| Setting | What it is |
|---|---|
| `DATABASE_URL` | The address of the database |
| `DATA_KEY` | The key that locks the health data. Keep a private copy and never change it: **without it, nobody can read the health data again** |
| `ADMIN_PHONE` | `9000000001`, a made-up number you use to sign in as admin |
| `ADMIN_PASSWORD` | Your admin password. It is used only the first time, to create the admin account |

Never put the secret values in a file on GitHub.

**The free database is only for testing.** It stops working 30 days after it was made, and Render deletes it 14 days later unless you upgrade it. Before then, upgrade it on Render, or make a database that does not expire (for example on [Neon](https://neon.com)) and put its address in `DATABASE_URL`.

**Two switches**

- `SIGNUP_OPEN=1` lets people create patient and doctor accounts. You approve each doctor on the admin page.
- `TEST_MODE=1` (the normal value) shows a warning on every page: made-up details only. Set it to `0` only when everything in the list below is done.

You can also add `CONTACT_EMAIL`, which everyone can see on the home page.

Render's free server sleeps after 15 quiet minutes. The home page still opens at once, and the sign-in buttons appear when the server is awake, after about a minute.

---

## Before real patients

The code follows the safety rules in your PDF, but these still need to happen:

1. **Clinical review**: doctors must review the red-flag list (`redflags.py`), the AI instructions (`ai.py`) and the drug list (`drugs.py`).
2. **Translations**: native speakers must check every language in `web/src/i18n.js`.
3. **Clinical validation** of the AI across Indian regions and skin tones (ethics committee).
4. **CDSCO**: check whether the software counts as a medical device (SaMD).
5. **NMC**: check doctors against the national/state registry before approving them.
6. **DPDP Act**: a privacy policy, data-retention rules, a grievance officer, and hosting in India.
7. **Production setup**: PostgreSQL, HTTPS, a real `DATA_KEY` in a secrets manager, backups, SMS OTP login, payments, and a self-hosted video server.
