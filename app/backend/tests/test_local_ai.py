"""
Tests for AI_MODE = "local". We replace the call to Ollama with a fake answer,
so the tests run without a model installed.
"""

import json

import httpx
import pytest

from gramcare import ai, config

GOOD_ANSWER = {
    "emergency_signs": [],
    "triage_level": "self_care",
    "symptom_category": "dermatological",
    "possible_conditions": [{"name": "Tinea", "likelihood": "high", "rationale": "Ring-shaped itchy patch."}],
    "image_findings": {"images_provided": True, "in_validated_scope": True, "confidence": 0.99, "observations": "Red ring."},
    "suggested_tests": [{"name": "KOH mount", "type": "lab", "reason": "Confirms fungus."}],
    "next_steps": ["Examine the patch."],
    "doctor_summary": {
        "chief_complaint": "Itchy patch", "history_of_present_illness": "3 weeks", "relevant_history": "None",
        "red_flags_screened": "None", "missing_information": "Vitals",
    },
}
PHOTO = {"mime": "image/jpeg", "base64": "abcd"}


@pytest.fixture
def fake_ollama(monkeypatch):
    """Turn on local mode. The test chooses what Ollama answers and can read what we sent."""
    fake = {"content": json.dumps(GOOD_ANSWER), "done_reason": "stop", "sent": None, "error": None}

    def fake_post(url, json, **kwargs):
        if fake["error"]:
            raise fake["error"]
        fake["sent"] = json
        body = {"message": {"content": fake["content"]}, "done_reason": fake["done_reason"]}
        return httpx.Response(200, json=body, request=httpx.Request("POST", url))

    monkeypatch.setattr(config, "AI_MODE", "local")
    monkeypatch.setattr(ai.httpx, "post", fake_post)
    return fake


def assess(severity="moderate", days=21, images=()):
    return ai.assess_case("itchy ring", {"severity": severity, "duration_days": days}, "hi", {}, [], list(images))


def test_local_model_writes_for_the_doctor_only(fake_ollama):
    result = assess(images=[PHOTO])
    assert result["source"] == "local"
    assert result["possible_conditions"][0]["name"] == "Tinea"
    # The patient gets our fixed Hindi text, and none of the model's ideas.
    assert result["patient_message"] == ai.PATIENT_TEXT["hi"][0]
    assert result["conditions_shown_to_patient"] is False
    # Even at 0.99 confidence, its photo findings are for the doctor only.
    assert result["image_findings"]["shown_to_patient"] is False
    assert fake_ollama["sent"]["messages"][1]["images"] == ["abcd"]


def test_local_model_cannot_lower_the_urgency(fake_ollama):
    # The model said "self_care", but 21 days is "urgent" in the rules.
    assert assess(days=21)["triage_level"] == "urgent"


def test_local_model_can_raise_the_urgency(fake_ollama):
    fake_ollama["content"] = json.dumps({**GOOD_ANSWER, "triage_level": "emergency"})
    assert assess(severity="mild", days=1)["triage_level"] == "emergency"


@pytest.mark.parametrize("problem", [
    {"error": httpx.ConnectError("Ollama is not running")},
    {"content": "not json"},
    {"content": "{}"},
    {"done_reason": "length"},
])
def test_falls_back_to_rules_when_local_model_fails(fake_ollama, problem):
    fake_ollama.update(problem)
    result = assess()
    assert result["source"] == "rules"
    assert result["ai_error"]


def test_patient_does_not_see_local_conditions_but_doctor_does(client, patient, doctor, fake_ollama):
    form = {"symptoms": "itchy ring on arm", "language": "hi", "details": json.dumps({"severity": "mild", "duration_days": 5})}
    case = client.post("/api/cases", data=form, headers=patient).json()["case"]
    assert case["assessment"]["source"] == "local"
    assert case["assessment"]["possible_conditions"] == []
    seen_by_doctor = client.get(f"/api/doctor/cases/{case['id']}", headers=doctor).json()
    assert seen_by_doctor["ai"]["possible_conditions"][0]["name"] == "Tinea"

    # The suggested test is hidden from the patient until the doctor approves it.
    assert case["tests"] == []
    test = seen_by_doctor["tests"][0]
    assert test["reason"] == "Confirms fungus."
    client.post(f"/api/doctor/tests/{test['id']}", json={"action": "approve", "note": "Please do this test."}, headers=doctor)
    shown = client.get(f"/api/cases/{case['id']}", headers=patient).json()["tests"][0]
    assert shown["name"] == "KOH mount"
    assert shown["doctor_note"] == "Please do this test."
    assert shown["reason"] == ""  # the model's own words never reach the patient


def test_steps_that_name_medicines_are_removed(fake_ollama):
    steps = ["Examine the patch.", "Give Ibuprofen 400 mg.", "Consider topical steroids.", "Start ORS.", "Ask about doctors seen before."]
    fake_ollama["content"] = json.dumps({**GOOD_ANSWER, "next_steps": steps})
    assert assess()["next_steps"] == ["Examine the patch.", "Ask about doctors seen before."]


def test_local_model_gets_at_most_two_tests(fake_ollama):
    fake_ollama["content"] = json.dumps({**GOOD_ANSWER, "suggested_tests": GOOD_ANSWER["suggested_tests"] * 5})
    assert len(assess()["suggested_tests"]) == 2


def test_a_test_called_none_is_dropped(fake_ollama):
    none_test = {"name": "None", "type": "other", "reason": "No test needed."}
    fake_ollama["content"] = json.dumps({**GOOD_ANSWER, "suggested_tests": [none_test]})
    assert assess()["suggested_tests"] == []


def test_patient_sees_fixed_text_when_local_model_says_emergency(client, patient, fake_ollama):
    answer = {**GOOD_ANSWER, "triage_level": "emergency", "emergency_signs": ["Looks like sepsis"]}
    fake_ollama["content"] = json.dumps(answer)
    form = {"symptoms": "feeling unwell", "language": "en", "details": "{}"}
    response = client.post("/api/cases", data=form, headers=patient)
    assert response.json()["emergency"] is not None
    assert "sepsis" not in response.text
    # The doctor still gets the model's own words.
    assert "Looks like sepsis" in assess()["next_steps"][0]


@pytest.mark.parametrize("text", ["fever with chills", "दो दिन से बुखार और ठंड लग रही है"])
def test_fever_with_chills_is_urgent(monkeypatch, text):
    monkeypatch.setattr(config, "AI_MODE", "rules")
    result = ai.assess_case(text, {"severity": "mild", "duration_days": 2}, "hi", {}, [], [])
    assert result["triage_level"] == "urgent"
