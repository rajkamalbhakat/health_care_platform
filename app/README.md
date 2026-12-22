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

## 3. Run the tests

```powershell
cd app\backend
python -m pytest
```
There are 25 tests. They cover the red-flag gate in 5 languages, the prescription rules, login and access control, encryption, the full patient → doctor → prescription flow, and data export and deletion.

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
| `AI_MODE` | `claude` | `claude` = use Claude; `rules` = offline keyword rules only |
| `ANTHROPIC_API_KEY` | (none) | Your Claude API key |
| `CLAUDE_MODEL` | `claude-opus-5-5` | Which Claude model to use |
| `CLAUDE_EFFORT` | `medium` | How hard the AI thinks: `low` / `medium` / `high` |
| `IMAGE_CONFIDENCE_THRESHOLD` | `0.7` | Photo findings below this are not shown to the patient |
| `DATA_KEY` | dev key in `data/` | 64 hex characters used to encrypt health data. **Set this in production and keep it secret** |
| `DATABASE_URL` | SQLite in `app/backend/data/` | Use PostgreSQL in production |
| `SEED_DEMO` | `1` | `0` = don't create the demo accounts |

To start fresh, stop the server and delete the `app\backend\data` folder.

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
