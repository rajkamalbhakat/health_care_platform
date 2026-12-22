"""
Tests for PUBLIC_DEMO=1, the settings used by the online demo.
"""

import os
import subprocess
import sys

from gramcare import config
from gramcare.seed import DEMO_ADMIN, demo_password


def test_no_sign_up_in_the_public_demo(client, monkeypatch):
    monkeypatch.setattr(config, "PUBLIC_DEMO", True)
    monkeypatch.setattr(config, "SIGNUP_OPEN", False)
    body = {"role": "patient", "name": "Test Person", "phone": "9876500000", "password": "long-enough-1", "consents": {}}
    assert client.post("/api/auth/register", json=body).status_code == 403
    assert client.get("/api/health").json()["public_demo"] is True


def test_public_demo_uses_the_private_password(monkeypatch):
    assert demo_password(DEMO_ADMIN) == "admin-demo-123"
    monkeypatch.setattr(config, "PUBLIC_DEMO", True)
    monkeypatch.setattr(config, "DEMO_PASSWORD", "a-private-password")
    assert demo_password(DEMO_ADMIN) == "a-private-password"


def test_public_demo_refuses_to_start_without_a_password():
    env = {**os.environ, "PUBLIC_DEMO": "1", "DEMO_PASSWORD": ""}
    run = subprocess.run([sys.executable, "-c", "import gramcare.config"], env=env, capture_output=True, text=True)
    assert run.returncode != 0
    assert "DEMO_PASSWORD" in run.stderr
