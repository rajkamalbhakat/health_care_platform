# How to read this code

Read the files in this order. Each one builds on the one before it, and each
matches a phase of your learning plan.

## The big picture

```
Phone browser (React)  ──HTTP + JSON──▶  FastAPI (Python)  ──▶  SQLite database
   app/web/src                            app/backend/gramcare      (encrypted fields)
                                                │
                                                └──▶ Claude API (AI assessment)
```

What happens when a patient reports a problem:

1. `NewCase.jsx` collects answers, text, voice and photos, and sends them to `POST /api/cases`.
2. `routers/patient.py → create_case()` saves the case.
3. `redflags.py → detect_red_flags()` checks for emergencies. If it finds one, it **stops here** and the patient sees 108/112.
4. Otherwise `ai.py → assess_case()` asks Claude (or the offline rules) for guidance.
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
| 10 | `ai.py` | Calling Claude, structured output, safety guardrails, fallback | 6 |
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
| `pages/Login.jsx` | Sign in and sign up, with consent |
| `pages/patient/*.jsx` | Patient screens |
| `pages/doctor/*.jsx` | Doctor screens |
| `pages/Consultation.jsx` | Chat, call link and prescription (both roles) |
| `pages/Admin.jsx` | Doctor verification |

## Exercises to learn from the real code

1. **Easy:** add `"heat stroke"` to `RED_FLAGS` in `redflags.py`, then add a test for it in `tests/test_rules.py`.
2. **Easy:** add a medicine to `DRUGS` in `drugs.py` and check that it appears in the doctor's prescription form.
3. **Medium:** add a `"blood_group"` field to `PatientProfile` (`models.py`) and to sign-up (`routers/auth.py`). Delete `data/` to recreate the database.
4. **Medium:** in `routers/doctor.py → queue()`, also show how many hours each case has been waiting.
5. **Harder:** add Marathi: a new entry in `config.LANGUAGES` and in `web/src/i18n.js`.
