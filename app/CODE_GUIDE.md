# How to read this code

Read the files in this order. Each one builds on the one before it, and each
matches a phase of your learning plan.

## The big picture

```
Phone browser (React)  ──HTTP + JSON──▶  FastAPI (Python)  ──▶  SQLite database
   app/web/src                            app/backend/gramcare      (encrypted fields)
                                                │
                                                └──▶ Claude API, or a local model (AI assessment)
```

What happens when a patient reports a problem:

1. `NewCase.jsx` collects answers, text, voice and photos, and sends them to `POST /api/cases`.
2. `routers/patient.py → create_case()` saves the case.
3. `redflags.py → detect_red_flags()` checks for emergencies. If it finds one, it **stops here** and the patient sees 108/112.
4. Otherwise `ai.py → assess_case()` asks Claude, a local model or the offline rules (your `AI_MODE` setting) for guidance.
5. Suggested tests are saved as `pending_review`, waiting for a doctor.
6. The doctor sees the case in `routers/doctor.py → queue()`, most urgent first.

## Backend (Python): `app/backend/gramcare/`

| # | File | What it teaches | Plan phase |
|---|------|-----------------|------------|
| 1 | `config.py` | Settings from environment variables | 0 |
| 2 | `redflags.py` | Lists of dicts, loops, functions, regular expressions | 0.5 + 5 |
| 3 | `drugs.py` | Data as Python lists and dicts, rule-checking functions | 0.5 + 9 |
| 4 | `db.py` | Connecting to a database | 2 |
| 5 | `models.py` | Database tables as Python classes (SQLAlchemy), automatic encryption | 2 + 4 |
| 6 | `security.py` | Encryption, password hashing, tokens | 3 + 4 |
| 7 | `deps.py` | Who is logged in, and role checks (FastAPI dependencies) | 3 |
| 8 | `routers/auth.py` | Your first full API: sign-up and login with Pydantic | 1 + 3 |
| 9 | `routers/patient.py` | File uploads, the main case flow, privacy features | 6 + 7 |
| 10 | `ai.py` | Calling Claude or a local model, structured output, safety guardrails, fallback | 6 |
| 11 | `routers/doctor.py` | Sorting, filtering, the doctor workflow | 9 |
| 12 | `routers/consult.py` | Booking, chat, prescriptions | 9 + 10 |
| 13 | `routers/admin.py` | Admin-only routes | 3 |
| 14 | `main.py` | Putting it all together | 1 |
| 15 | `tests/` | How to prove each part works | 11 |

**Tip:** start the server and open http://localhost:8000/docs. Every route
in `routers/` shows up there, and you can try it with the "Try it out" button.

## Frontend (React): `app/web/src/`

| File | What it does |
|------|--------------|
| `main.jsx` | Starts React |
| `App.jsx` | Who is logged in, language, and which page to show |
| `api.js` | Every call to the backend goes through `api()` |
| `i18n.js` | All patient-facing text in 5 languages |
| `lib/media.js` | Photo compression, voice, offline saving |
| `pages/Home.jsx` | The public home page |
| `pages/Login.jsx` | Sign in and sign up, with consent |
| `pages/patient/*.jsx` | Patient screens |
| `pages/doctor/*.jsx` | Doctor screens |
| `pages/Consultation.jsx` | Chat, call link and prescription (both roles) |
| `pages/Admin.jsx` | Doctor verification |

## How the local AI model works

Open `backend/gramcare/ai.py` and read these functions in order:

1. `assess_case()` looks at `AI_MODE` and picks a function: Claude, the local model or the rules. If the AI fails, it uses the rules.
2. `describe_case()` turns the patient's answers into plain text.
3. `assess_with_local()` sends that text to **Ollama**, a program on your laptop that runs the model. It is a normal HTTP request, like the ones your website sends to FastAPI.
4. `DoctorAssessment` is the shape the answer must have. Pydantic checks it, so a broken answer never reaches the doctor.
5. `apply_guardrails()` adds our own safety rules. A small model is often wrong, so its ideas go to the doctor and not to the patient. Any step that names a medicine is removed.
6. `patient_test_list()` in `routers/patient.py` hides the model's tests from the patient until a doctor approves them.

**A real bug we found:** the first version hid the model's *conditions* from the patient but forgot its *tests*. Trying it with made-up patients showed the mistake, and now a test checks for it.

`tests/test_local_ai.py` shows each rule working with a fake model.

**Words to know:** a *model* is a big file of numbers that has learned patterns from text. *4b* means 4 billion of those numbers. A *prompt* is the text we send it (`SYSTEM_PROMPT`).

## How the online demo works

| File | What it does |
|------|--------------|
| `Dockerfile` | The recipe: build the website, install Python packages, start the server |
| `.dockerignore` | Files that must never go into the container, such as your database |
| `render.yaml` (main folder) | Tells the hosting company, Render, to use that recipe |
| `config.py` (`PUBLIC_DEMO`) | Online safety: no sign-up, a warning banner, a private password |

## How the official website works

```
your phone  ->  Vercel (pages)  ->  /api/...  ->  Render (Python)  ->  PostgreSQL
```

1. `vercel.json` builds the React website, and its `rewrites` rule passes every `/api/...` request to Render.
2. The Python server may be asleep. So `App.jsx` shows the home page at once and asks `/api/health` every 5 seconds until the server answers.
3. `/api/health` (in `main.py`) says which kind of site this is: are accounts ready, is sign-up open, is it test mode.
4. `config.py` opens accounts only when all four private settings are filled in. `seed.py` then creates the first admin.
5. The words are in `homeText.js`: `HOME_TEXT` is the normal text and `TEST_TEXT` replaces a few lines in test mode.
6. `Cache-Control: no-store` in `main.py` tells Vercel never to keep a copy of anyone's health data.
7. `routers/auth.py` allows 10 sign-in tries a minute, counted per visitor and per phone number.

## Exercises to learn from the real code

1. **Easy:** add `"heat stroke"` to `RED_FLAGS` in `redflags.py`, then add a test for it in `tests/test_rules.py`.
2. **Easy:** add a medicine to `DRUGS` in `drugs.py` and check that it appears in the doctor's prescription form.
3. **Medium:** add a `"blood_group"` field to `PatientProfile` (`models.py`) and to sign-up (`routers/auth.py`). Delete `data/` to recreate the database.
4. **Medium:** in `routers/doctor.py → queue()`, also show how many hours each case has been waiting.
5. **Medium:** change one line in `SYSTEM_PROMPT` in `ai.py`, report the same made-up case again with `AI_MODE=local`, and compare the doctor's summary.
6. **Harder:** add Marathi: a new entry in `config.LANGUAGES` and in `web/src/i18n.js`.
