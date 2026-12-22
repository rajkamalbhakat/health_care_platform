"""
Settings for the whole app, read from environment variables.

An "environment variable" is a value you set outside the code (for example in
PowerShell: $env:AI_MODE = "rules"). Secrets like API keys must live here,
never inside the code, so they never end up on GitHub.
"""

import os
import re
from pathlib import Path

# Folder that holds the database file and the development encryption key.
# Path(__file__) is this file; .parent goes one folder up each time.
BACKEND_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.getenv("DATA_DIR", BACKEND_DIR / "data"))

# On your laptop we use an SQLite file. Online you set DATABASE_URL to a
# PostgreSQL address, so the data is kept when the server restarts.
DATABASE_URL = os.getenv("DATABASE_URL") or f"sqlite:///{DATA_DIR / 'gramcare.db'}"

# 64 hex characters = 32 bytes, used to encrypt health data in the database.
# If it is not set, security.py creates a development key in DATA_DIR.
DATA_KEY = os.getenv("DATA_KEY")

# "claude" = use the Claude API (needs ANTHROPIC_API_KEY).
# "local"  = use a free model on this computer through Ollama (no key needed).
# "rules"  = use only the simple keyword rules (works offline, no key needed).
AI_MODE = os.getenv("AI_MODE", "claude")
CLAUDE_MODEL = os.getenv("CLAUDE_MODEL", "claude-opus-5-5")
CLAUDE_EFFORT = os.getenv("CLAUDE_EFFORT", "medium")

# Settings for AI_MODE = "local". 127.0.0.1 means "this computer", so patient
# data does not leave it.
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434")
LOCAL_MODEL = os.getenv("LOCAL_MODEL", "qwen3.5:4b")
LOCAL_TIMEOUT_SECONDS = float(os.getenv("LOCAL_TIMEOUT_SECONDS", "180"))

# Photo findings are shown to the patient only if the AI is at least this confident.
IMAGE_CONFIDENCE_THRESHOLD = float(os.getenv("IMAGE_CONFIDENCE_THRESHOLD", "0.7"))

# Create demo accounts (doctors, patient, admin) on first start. Set to "0" to turn off.
SEED_DEMO = os.getenv("SEED_DEMO", "1") == "1"

# Set PUBLIC_DEMO=1 when the app is online. Sign-up is turned off, a warning is
# shown on every page, and all demo accounts use DEMO_PASSWORD instead of the
# passwords in the README (which everyone on GitHub can read).
PUBLIC_DEMO = os.getenv("PUBLIC_DEMO", "0") == "1"
DEMO_PASSWORD = os.getenv("DEMO_PASSWORD")
if PUBLIC_DEMO and len(DEMO_PASSWORD or "") < 12:
    raise RuntimeError("PUBLIC_DEMO needs a DEMO_PASSWORD of at least 12 characters.")

# Set OFFICIAL_SITE=1 for the official website. It shows the public home page
# and never creates demo accounts. Sign-in works only after ALL the settings in
# `official_settings` are filled in; until then only the home page is online.
OFFICIAL_SITE = os.getenv("OFFICIAL_SITE", "0") == "1"
ADMIN_PHONE = re.sub(r"\D", "", os.getenv("ADMIN_PHONE", ""))[-10:]  # "+91 98..." becomes 10 digits
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")
CONTACT_EMAIL = os.getenv("CONTACT_EMAIL", "")  # shown on the home page
DEMO_URL = os.getenv("DEMO_URL", "")  # the "Try the demo" button

ACCOUNTS_READY = True
if OFFICIAL_SITE:
    if PUBLIC_DEMO:
        raise RuntimeError("Use OFFICIAL_SITE or PUBLIC_DEMO, not both.")
    SEED_DEMO = False
    official_settings = ["DATABASE_URL", "DATA_KEY", "ADMIN_PHONE", "ADMIN_PASSWORD"]
    missing = [name for name in official_settings if not os.getenv(name)]
    ACCOUNTS_READY = not missing
    if missing:
        print(f"Only the home page is open. Settings still missing: {', '.join(missing)}")
    if ACCOUNTS_READY and not DATABASE_URL.startswith("postgres"):
        raise RuntimeError("The official site needs a PostgreSQL DATABASE_URL.")
    if ACCOUNTS_READY and len(ADMIN_PASSWORD) < 12:
        raise RuntimeError("ADMIN_PASSWORD needs at least 12 characters.")

# The official site starts in test mode: every page warns people not to enter
# real health information. Set TEST_MODE=0 only after finishing "Before real
# patients" in the README!
TEST_MODE = OFFICIAL_SITE and os.getenv("TEST_MODE", "1") != "0"

# Online, visitors reach us through Vercel and Render, which pass on the
# visitor's own address in a header (see `visitor_address` in routers/auth.py).
BEHIND_PROXY = OFFICIAL_SITE or PUBLIC_DEMO

# Can new people create accounts? Always closed on the online demo. Closed on the
# official site unless you set SIGNUP_OPEN=1.
SIGNUP_OPEN = not PUBLIC_DEMO and os.getenv("SIGNUP_OPEN", "0" if OFFICIAL_SITE else "1") == "1"

# How long a login lasts.
SESSION_DAYS = 14

# Biggest upload we accept (5 MB). Photos are compressed in the browser first.
MAX_UPLOAD_BYTES = 5 * 1024 * 1024

LANGUAGES = {"en": "English", "hi": "Hindi", "bn": "Bengali", "ta": "Tamil", "te": "Telugu"}

# Version of the consent text. If you change the wording, change the version,
# so the consent log shows exactly what each person agreed to.
CONSENT_VERSION = "2026-12-v1"
CONSENT_PURPOSES = {
    "data_processing": "Store and process my health information to provide care on this platform.",
    "teleconsultation": "Receive medical consultation remotely (chat / audio / video) from a registered doctor.",
    "ai_assessment": "Let the AI assistant prepare preliminary guidance and a case summary for the doctor.",
    "image_ai": "Let the AI assistant look at photos I upload (skin / visible conditions only).",
}

# Emergency numbers in India.
EMERGENCY_NUMBERS = {"national": "112", "ambulance": "108", "mental_health": "14416"}
