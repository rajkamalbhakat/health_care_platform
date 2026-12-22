"""
End-to-end tests of the API: a patient reports problems, a doctor reviews,
approves tests, consults and prescribes. Tests run in file order.
"""

import io

from conftest import login

from gramcare.seed import DEMO_DOCTORS

state = {}  # values shared between the tests below


def register(client, **fields):
    body = {"name": "Ravi Kumar", "phone": "9876543210", "password": "longpassword", "dob": "1990-01-01",
            "consents": {"data_processing": True, "teleconsultation": True, "ai_assessment": True}}
    body.update(fields)
    return client.post("/api/auth/register", json=body)


def test_registration_rules(client):
    assert register(client, phone="12345").status_code == 400  # bad phone
    assert register(client, consents={"data_processing": True}).status_code == 400  # missing teleconsultation consent
    r = register(client, phone="9876543211", dob="2016-01-01")  # child without guardian
    assert "guardian" in r.json()["detail"]
    r = register(client, language="ta")
    assert r.status_code == 201
    assert r.json()["token"]


def test_emergency_skips_the_ai(client, patient):
    r = client.post("/api/cases", headers=patient, data={"symptoms": "मेरे सीने में दर्द है और पसीना आ रहा है", "language": "hi"})
    assert r.status_code == 201
    body = r.json()
    assert body["case"]["status"] == "emergency"
    assert body["case"]["assessment"] is None  # AI never ran
    assert body["emergency"]["numbers"]["ambulance"] == "108"


def test_normal_case_gets_guidance_and_tests_wait_for_doctor(client, patient):
    photo = ("rash.jpg", io.BytesIO(b"\xff\xd8\xff\xd9"), "image/jpeg")
    r = client.post(
        "/api/cases", headers=patient, files=[("photos", photo)],
        data={"symptoms": "Itchy ring shaped rash on my arm for 10 days", "language": "hi",
              "details": '{"areas": ["skin"], "duration_days": 10, "severity": "moderate"}'},
    )
    assert r.status_code == 201, r.text
    case = r.json()["case"]
    assert case["status"] == "ai_ready"
    assert case["category"] == "dermatological"
    assert case["tests"] and all(t["status"] == "pending_review" for t in case["tests"])
    assert case["assessment"]["image_observations"] is None  # photo not interpreted for the patient
    assert "doctor_summary" not in case["assessment"]  # doctor-only content hidden
    state["case_id"] = case["id"]
    state["test_id"] = case["tests"][0]["id"]


def test_doctor_queue_and_test_approval(client, doctor, patient):
    queue = client.get("/api/doctor/queue", headers=doctor).json()
    assert queue[0]["triage_level"] == "emergency"  # most urgent first

    detail = client.get(f"/api/doctor/cases/{state['case_id']}", headers=doctor).json()
    assert detail["patient"]["allergies"] == "Sulfa drugs"
    assert detail["ai"]["doctor_summary"]["chief_complaint"]

    r = client.post(f"/api/doctor/tests/{state['test_id']}", headers=doctor, json={"action": "modify", "name": "KOH mount (both patches)"})
    assert r.status_code == 200
    case = client.get(f"/api/cases/{state['case_id']}", headers=patient).json()
    assert case["tests"][0]["status"] == "approved"
    assert case["tests"][0]["name"] == "KOH mount (both patches)"


def test_access_control(client):
    # An unverified doctor cannot see the queue.
    r = client.post("/api/auth/register", json={"role": "doctor", "name": "Dr New", "phone": "9811111111", "password": "longpassword",
                                                "rmp_number": "X-1", "council": "NMC", "consents": {"data_processing": True}})
    new_doctor = {"Authorization": f"Bearer {r.json()['token']}"}
    assert client.get("/api/doctor/queue", headers=new_doctor).status_code == 403
    # Another patient cannot open this patient's case.
    other = login(client, {"phone": "9876543210", "password": "longpassword"})
    assert client.get(f"/api/cases/{state['case_id']}", headers=other).status_code == 404
    # Nobody without a login gets in.
    assert client.get("/api/cases").status_code == 401


def test_booking_chat_and_prescription_rules(client, patient, doctor):
    doctors = client.get("/api/doctors", headers=patient).json()
    dr = next(d for d in doctors if d["name"] == DEMO_DOCTORS[0]["name"])
    r = client.post("/api/consultations", headers=patient,
                    json={"case_id": state["case_id"], "slot_id": dr["slots"][0]["id"], "mode": "audio", "consent": True})
    assert r.status_code == 201
    assert r.json()["fee_inr"] == 99
    consult_id = r.json()["id"]

    assert client.post(f"/api/consultations/{consult_id}/messages", headers=doctor, json={"body": "Namaste, please show the rash."}).status_code == 201

    # List A (clotrimazole) on a first AUDIO consult, plus a prohibited drug -> 2 problems.
    bad = {"diagnosis": "Tinea", "items": [
        {"drug_id": "clotrimazole", "dose": "thin layer", "frequency": "BD", "duration": "4 weeks"},
        {"drug_id": "tramadol", "dose": "1", "frequency": "OD", "duration": "1 day"}]}
    r = client.post(f"/api/consultations/{consult_id}/prescription", headers=doctor, json=bad)
    assert r.status_code == 422
    assert len(r.json()["detail"]["problems"]) == 2

    good = {"diagnosis": "Allergic dermatitis", "followup_days": 7,
            "items": [{"drug_id": "cetirizine", "dose": "1 tablet", "frequency": "At night", "duration": "5 days"}]}
    r = client.post(f"/api/consultations/{consult_id}/prescription", headers=doctor, json=good)
    assert r.status_code == 201
    assert r.json()["doctor"]["rmp_number"] == "KMC-123456"

    assert client.post(f"/api/consultations/{consult_id}/status", headers=doctor, json={"status": "completed"}).status_code == 200
    history = client.get("/api/history", headers=patient).json()
    assert len(history["prescriptions"]) == 1


def test_data_is_encrypted_in_the_database(client):
    import sqlite3

    from conftest import TEMP
    row = sqlite3.connect(f"{TEMP}/test.db").execute("SELECT symptoms FROM cases WHERE id = ?", (state["case_id"],)).fetchone()
    assert b"rash" not in row[0]  # stored bytes are unreadable


def test_export_and_erase(client):
    r = register(client, name="Temp Person", phone="9822222222")
    headers = {"Authorization": f"Bearer {r.json()['token']}"}
    assert client.get("/api/privacy/export", headers=headers).json()["user"]["name"] == "Temp Person"
    assert client.post("/api/privacy/erase", headers=headers, json={"password": "wrong"}).status_code == 403
    assert client.post("/api/privacy/erase", headers=headers, json={"password": "longpassword"}).status_code == 200
    assert client.get("/api/me", headers=headers).status_code == 401


def test_patient_without_ai_consent_still_gets_safety_advice(client):
    token = register(client, phone="9876543219", consents={"data_processing": True, "teleconsultation": True}).json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    r = client.post("/api/cases", headers=headers, data={"symptoms": "mild cough for 2 days", "language": "en"})
    case = r.json()["case"]
    assert case["assessment"]["source"] == "none"  # no AI was used
    assert any("108" in step for step in case["assessment"]["patient_next_steps"])
    assert case["tests"] == [] and case["assessment"]["possible_conditions"] == []
