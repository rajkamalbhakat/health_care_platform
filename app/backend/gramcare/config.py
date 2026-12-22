"""
Settings for the whole app, read from environment variables.

An "environment variable" is a value you set outside the code (for example in
PowerShell: $env:AI_MODE = "rules"). Secrets like API keys must live here,
never inside the code, so they never end up on GitHub.
"""

import os
from pathlib import Path

# Folder that holds the database file and the development encryption key.
# Path(__file__) is this file; .parent goes one folder up each time.
BACKEND_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.getenv("DATA_DIR", BACKEND_DIR / "data"))

# SQLite database file. In production you would use PostgreSQL instead.
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{DATA_DIR / 'gramcare.db'}")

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
