"""
Tests for OFFICIAL_SITE=1. Settings are read when Python starts, so each test
starts a new Python with its own settings.
"""

import json
import os
import subprocess
import sys

FULL = {
    "DATABASE_URL": "postgresql://user:pass@localhost/db", "DATA_KEY": "ab" * 32,
    "ADMIN_PHONE": "9876500001", "ADMIN_PASSWORD": "a-long-password",
}
SHOW = """
import json
from gramcare import config
print(json.dumps([config.ACCOUNTS_READY, config.SIGNUP_OPEN, config.SEED_DEMO]))
"""
HOME_ONLY = """
import json
from fastapi.testclient import TestClient
from gramcare.main import app
with TestClient(app) as c:
    login = c.post("/api/auth/login", json={"phone": "9000000001", "password": "admin-demo-123"})
    print(json.dumps([c.get("/api/health").status_code, login.status_code, c.get("/openapi.json").text[:15]]))
"""


def run(code, **settings):
    env = {k: v for k, v in os.environ.items() if k not in FULL}
    env.update({"OFFICIAL_SITE": "1", **settings})
    return subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True)


def test_without_settings_only_the_home_page_is_open():
    assert json.loads(run(SHOW).stdout.splitlines()[-1]) == [False, False, False]
    result = run(HOME_ONLY)
    health, login, docs = json.loads(result.stdout.splitlines()[-1])
    assert (health, login) == (200, 503)
    assert "openapi" not in docs


def test_with_all_settings_sign_in_is_ready_but_sign_up_is_closed():
    assert json.loads(run(SHOW, **FULL).stdout) == [True, False, False]


def test_half_filled_settings_keep_accounts_closed():
    result = run(SHOW, DATABASE_URL=FULL["DATABASE_URL"], SIGNUP_OPEN="1")
    assert "ADMIN_PASSWORD" in result.stdout.splitlines()[0]  # says what is missing
    assert json.loads(result.stdout.splitlines()[-1])[0] is False


def test_the_site_is_in_test_mode_until_you_turn_it_off():
    code = "from gramcare import config; print(config.TEST_MODE)"
    assert run(code, SIGNUP_OPEN="1", **FULL).stdout.strip() == "True"
    assert run(code, SIGNUP_OPEN="1", TEST_MODE="0", **FULL).stdout.strip() == "False"


def test_data_key_can_be_made_by_renders_generate_button():
    code = "from gramcare.security import _load_key; print(len(_load_key()))"
    assert run(code, **{**FULL, "DATA_KEY": "q" * 43 + "="}).stdout.strip() == "32"


def test_unsafe_settings_stop_the_server():
    assert "PostgreSQL" in run(SHOW, **{**FULL, "DATABASE_URL": "sqlite:///x.db"}).stderr
    assert "12 characters" in run(SHOW, **{**FULL, "ADMIN_PASSWORD": "short"}).stderr
    assert "not both" in run(SHOW, PUBLIC_DEMO="1", DEMO_PASSWORD="long-enough-password").stderr
