"""
Medicine list and the prescription rules from India's
Telemedicine Practice Guidelines 2020 (TPG).

TPG puts medicines into lists:
  O - safe, over-the-counter type. Allowed in any consultation.
  A - relatively safe. In a FIRST consultation only by VIDEO.
      Can be re-filled in a follow-up by any mode.
  B - add-on medicines for an illness already diagnosed in person.
      Only in a FOLLOW-UP consultation.
  X - prohibited (Schedule X / NDPS drugs). Never by teleconsultation.

DEMO LIST: a pharmacologist must check every entry before real use.
"""

import re

DRUGS = [
    {"id": "paracetamol", "name": "Paracetamol 500 mg tablet", "list": "O"},
    {"id": "ors", "name": "Oral Rehydration Salts (ORS) sachet", "list": "O"},
    {"id": "zinc", "name": "Zinc 20 mg dispersible tablet", "list": "O"},
    {"id": "cetirizine", "name": "Cetirizine 10 mg tablet", "list": "O"},
    {"id": "calamine", "name": "Calamine lotion", "list": "O"},
    {"id": "antacid", "name": "Antacid gel", "list": "O"},
    {"id": "ifa", "name": "Iron + Folic Acid tablet", "list": "O"},
    {"id": "clotrimazole", "name": "Clotrimazole 1% cream", "list": "A"},
    {"id": "mupirocin", "name": "Mupirocin 2% ointment", "list": "A"},
    {"id": "permethrin", "name": "Permethrin 5% cream", "list": "A"},
    {"id": "amoxicillin", "name": "Amoxicillin 500 mg capsule", "list": "A"},
    {"id": "azithromycin", "name": "Azithromycin 500 mg tablet", "list": "A"},
    {"id": "omeprazole", "name": "Omeprazole 20 mg capsule", "list": "A"},
    {"id": "ibuprofen", "name": "Ibuprofen 400 mg tablet", "list": "A"},
    {"id": "albendazole", "name": "Albendazole 400 mg tablet", "list": "A"},
    {"id": "salbutamol_inhaler", "name": "Salbutamol 100 mcg inhaler", "list": "B"},
    {"id": "amlodipine", "name": "Amlodipine 5 mg tablet", "list": "B"},
    {"id": "metformin", "name": "Metformin 500 mg tablet", "list": "B"},
    {"id": "atorvastatin", "name": "Atorvastatin 10 mg tablet", "list": "B"},
    {"id": "tramadol", "name": "Tramadol (NDPS)", "list": "X"},
    {"id": "codeine_syrup", "name": "Codeine cough syrup (NDPS)", "list": "X"},
    {"id": "alprazolam", "name": "Alprazolam (NDPS)", "list": "X"},
    {"id": "morphine", "name": "Morphine (NDPS)", "list": "X"},
]

# Same data, but looked up by id: DRUG_BY_ID["ors"] -> {...}
DRUG_BY_ID = {d["id"]: d for d in DRUGS}

# Words that mean a sentence is about medicine: the first word of every medicine
# above ("ibuprofen"), plus other common names. Not a complete list!
MEDICINE_WORDS = {d["name"].split()[0].lower() for d in DRUGS} - {"oral", "iron"}
MEDICINE_WORDS |= {
    "ors", "oral rehydration", "acetaminophen", "aspirin", "diclofenac", "nsaid", "steroid", "corticosteroid",
    "hydrocortisone", "prednisolone", "antibiotic", "antifungal", "antihistamine", "antipyretic", "antimalarial",
    "artemisinin", "chloroquine", "doxycycline", "ciprofloxacin", "fluconazole", "terbinafine", "ketoconazole", "insulin",
}


def mentions_medicine(text: str) -> bool:
    """True if the text names a medicine. "s?" also catches plurals like "steroids"."""
    return any(re.search(rf"\b{re.escape(word)}s?\b", text.lower()) for word in MEDICINE_WORDS)


def check_prescription_rules(items: list[dict], mode: str, is_followup: bool) -> list[str]:
    """
    Check a list of prescription items against the TPG rules.
    Returns a list of problems. An empty list means the prescription is allowed.
    """
    problems = []
    if not items:
        problems.append("Add at least one medicine.")

    for item in items:
        drug = DRUG_BY_ID.get(item.get("drug_id"))
        if drug is None:
            problems.append(f"Unknown medicine '{item.get('drug_id')}'. Only medicines from the list can be prescribed.")
            continue

        if drug["list"] == "X":
            problems.append(f"{drug['name']} is prohibited in teleconsultation (Schedule X / NDPS).")
        if drug["list"] == "A" and not is_followup and mode != "video":
            problems.append(f"{drug['name']} is List A: a first consultation must be by video to prescribe it.")
        if drug["list"] == "B" and not is_followup:
            problems.append(f"{drug['name']} is List B: only allowed in a follow-up for an illness already diagnosed in person.")
        if not (item.get("dose") and item.get("frequency") and item.get("duration")):
            problems.append(f"Fill dose, frequency and duration for {drug['name']}.")

    return problems


# Ready-made prescriptions the doctor can load with one click and then edit.
TEMPLATES = [
    {
        "id": "viral_fever",
        "title": "Viral fever (uncomplicated)",
        "diagnosis": "Acute febrile illness, likely viral",
        "items": [
            {"drug_id": "paracetamol", "dose": "1 tablet", "frequency": "Every 6-8 hours if fever (max 4/day)", "duration": "3 days"},
            {"drug_id": "ors", "dose": "1 sachet in 1 L water", "frequency": "Sip through the day", "duration": "3 days"},
        ],
        "advice": "Rest and fluids. Call 108 if fever lasts more than 3 days, rash, bleeding, confusion or breathing difficulty.",
        "followup_days": 3,
    },
    {
        "id": "diarrhoea",
        "title": "Acute watery diarrhoea",
        "diagnosis": "Acute gastroenteritis without dehydration",
        "items": [
            {"drug_id": "ors", "dose": "1 sachet in 1 L water", "frequency": "After every loose stool", "duration": "Until stools are normal"},
            {"drug_id": "zinc", "dose": "1 tablet", "frequency": "Once daily", "duration": "14 days"},
        ],
        "advice": "Continue normal food. Seek care if blood in stool, unable to drink, very sleepy or no urine for 8 hours.",
        "followup_days": 2,
    },
    {
        "id": "tinea",
        "title": "Fungal skin infection (tinea)",
        "diagnosis": "Tinea corporis (clinical)",
        "items": [{"drug_id": "clotrimazole", "dose": "Thin layer", "frequency": "Twice daily", "duration": "4 weeks"}],
        "advice": "Keep the area dry, wear loose cotton clothes, do not share towels.",
        "followup_days": 14,
    },
    {
        "id": "urticaria",
        "title": "Allergic rash (urticaria)",
        "diagnosis": "Acute urticaria",
        "items": [
            {"drug_id": "cetirizine", "dose": "1 tablet", "frequency": "Once at night", "duration": "5 days"},
            {"drug_id": "calamine", "dose": "Apply", "frequency": "Twice daily", "duration": "5 days"},
        ],
        "advice": "Avoid the trigger. Go to emergency at once if lips or tongue swell or breathing becomes difficult.",
        "followup_days": 5,
    },
    {
        "id": "htn_followup",
        "title": "Blood pressure follow-up (known patient)",
        "diagnosis": "Essential hypertension - follow-up",
        "items": [{"drug_id": "amlodipine", "dose": "1 tablet", "frequency": "Once daily", "duration": "30 days"}],
        "advice": "Less salt, daily walk, check BP weekly at the PHC or with the ASHA worker.",
        "followup_days": 30,
    },
]
