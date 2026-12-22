"""Tests for the safety rules: the red-flag gate and the prescription rules."""

import pytest

from gramcare.drugs import check_prescription_rules
from gramcare.redflags import detect_red_flags


@pytest.mark.parametrize("text, expected", [
    ("I have severe chest pain since morning", "chest_pain"),
    ("seene me dard ho raha hai", "chest_pain"),
    ("मेरे सीने में दर्द है", "chest_pain"),
    ("বুকে ব্যথা করছে", "chest_pain"),
    ("நெஞ்சு வலி இருக்கிறது", "chest_pain"),
    ("ఛాతీ నొప్పి గా ఉంది", "chest_pain"),
    ("my father's face is drooping and slurred speech", "stroke"),
    ("baby is not feeding and has fever", "infant"),
    ("snake bite on leg in the field", "poison_bite"),
    ("I want to end my life", "self_harm"),
    ("vomiting blood since night", "bleeding"),
    ("can't breathe properly", "breathing"),
])
def test_finds_red_flags_in_many_languages(text, expected):
    ids = [flag["id"] for flag in detect_red_flags(text)]
    assert expected in ids


@pytest.mark.parametrize("text", [
    "No chest pain, just a mild cough",
    "itchy rash on arm for a week",
    "सीने में दर्द नहीं है, बस खांसी",
])
def test_ignores_normal_complaints_and_negations(text):
    assert detect_red_flags(text) == []


def test_ticked_checkbox_counts_as_red_flag():
    assert detect_red_flags("", ["breathing"])[0]["id"] == "breathing"


def item(drug_id):
    return {"drug_id": drug_id, "dose": "1", "frequency": "OD", "duration": "3 days"}


def test_tpg_list_rules():
    # List O: always fine
    assert check_prescription_rules([item("paracetamol")], mode="chat", is_followup=False) == []
    # List A: first consult needs video
    assert len(check_prescription_rules([item("amoxicillin")], mode="audio", is_followup=False)) == 1
    assert check_prescription_rules([item("amoxicillin")], mode="video", is_followup=False) == []
    # List B: follow-up only
    assert len(check_prescription_rules([item("amlodipine")], mode="video", is_followup=False)) == 1
    assert check_prescription_rules([item("amlodipine")], mode="chat", is_followup=True) == []
    # Prohibited: never
    assert len(check_prescription_rules([item("morphine")], mode="video", is_followup=True)) == 1
    # Missing dose details
    assert len(check_prescription_rules([{"drug_id": "paracetamol"}], mode="video", is_followup=True)) == 1
