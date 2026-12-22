"""
Test setup. pytest runs this file first.

We point the app at a fresh temporary database and turn the AI off
(rules only), so tests are fast, free and work without internet.
"""

import os
import tempfile

TEMP = tempfile.mkdtemp(prefix="gramcare-test-")
os.environ["DATA_DIR"] = TEMP
os.environ["DATABASE_URL"] = f"sqlite:///{TEMP}/test.db"
os.environ["AI_MODE"] = "rules"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from gramcare.main import app  # noqa: E402
from gramcare.seed import DEMO_DOCTORS, DEMO_PATIENT  # noqa: E402


@pytest.fixture(scope="session")
def client():
    # "with" runs the app's startup code (create tables, demo accounts).
    with TestClient(app) as c:
        yield c


def login(client, account) -> dict:
    """Log in and return the header to send with requests."""
    r = client.post("/api/auth/login", json={"phone": account["phone"], "password": account["password"]})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


@pytest.fixture
def patient(client):
    return login(client, DEMO_PATIENT)


@pytest.fixture
def doctor(client):
    return login(client, DEMO_DOCTORS[0])
