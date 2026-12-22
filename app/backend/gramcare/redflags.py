"""
Emergency red-flag gate.

This runs BEFORE any AI. If the patient's words (or answers) contain an
emergency warning sign, we skip the AI completely and tell the patient to get
emergency care now. This is a hardcoded safety rule from the project spec.

It understands English, Hinglish (Hindi in English letters), and Hindi,
Bengali, Tamil and Telugu script. Doctors must review this list before launch.
"""

import re

# Each red flag has an id, a label for the doctor, and a list of patterns.
# A pattern is a "regular expression": a mini-language for matching text.
#   \s*   = any amount of spaces
#   (a|b) = a or b
#   ?     = the thing before is optional
RED_FLAGS = [
    {
        "id": "chest_pain",
        "label": "Chest pain / pressure",
        "patterns": [
            r"chest\s*(pain|tightness|pressure|heaviness)", r"pain\s+in\s+(my\s+)?chest", r"heart\s*attack",
            r"seene\s*(me|mein|main)\s*dard", r"chhati\s*(me|mein)?\s*dard",
            r"सीने\s*में\s*दर्द", r"छाती\s*में\s*दर्द", r"বুকে\s*ব্যথা", r"நெஞ்சு\s*வலி", r"ఛాతీ\s*నొప్పి",
        ],
    },
    {
        "id": "breathing",
        "label": "Severe difficulty breathing",
        "patterns": [
            r"(can'?t|cannot|unable to|difficulty|trouble|hard to)\s+breath", r"severe(ly)?\s+(short(ness)?\s+of\s+breath|breathless)",
            r"gasping", r"lips?\s+(turning\s+)?(blue|bluish)", r"choking", r"saa?ns?\s*(nahi|nahin|lene\s*me\s*taklif|phool)",
            r"सा(ँ|ं)स\s*(नहीं|लेने\s*में\s*तकलीफ|फूल)", r"শ্বাসকষ্ট", r"மூச்சு\s*(திணறல்|விட\s*முடியவில்லை)", r"ఊపిరి\s*(ఆడటం\s*లేదు|తీసుకోవడం\s*కష్టం)",
        ],
    },
    {
        "id": "stroke",
        "label": "Stroke signs (face droop, arm weakness, slurred speech)",
        "patterns": [
            r"face\s*(is\s*)?(droop|drooping|twisted)", r"slurred\s*speech", r"(can'?t|cannot)\s+(speak|talk)\s+(properly|clearly)",
            r"(weakness|numbness|paralysis)\s+(on|of|in)\s+(one|left|right)\s+side", r"\bstroke\b", r"lakwa",
            r"लकवा", r"পক্ষাঘাত", r"பக்கவாதம்", r"పక్షవాతం",
        ],
    },
    {
        "id": "unconscious",
        "label": "Unconscious / unresponsive / seizure",
        "patterns": [
            r"unconscious", r"not\s+(waking|responding)", r"unresponsive", r"fainted|passed\s+out", r"seizure|convulsion|\bfits?\b",
            r"behosh", r"बेहोश", r"दौरा\s*पड़", r"অজ্ঞান", r"খিঁচুনি", r"மயக்கம்", r"வலிப்பு", r"స్పృహ\s*లేదు", r"మూర్ఛ",
        ],
    },
    {
        "id": "bleeding",
        "label": "Severe bleeding / vomiting or coughing blood",
        "patterns": [
            r"(heavy|severe|uncontrolled|lot of)\s+bleeding", r"bleeding\s+(won'?t|will not|does not|doesn'?t)\s+stop",
            r"(vomit(ing)?|cough(ing)?)\s+(up\s+)?blood", r"blood\s+in\s+(vomit|stool)", r"black\s+(tarry\s+)?stool",
            r"khoon\s*(ki\s*)?(ulti|bah)", r"खून\s*की\s*उल्टी", r"बहुत\s*खून", r"রক্ত\s*বমি", r"இரத்த\s*வாந்தி", r"రక్తం\s*వాంతి",
        ],
    },
    {
        "id": "pregnancy",
        "label": "Pregnancy emergency (bleeding, severe pain, fits)",
        "patterns": [r"pregnan\w*.{0,40}(bleeding|severe\s+pain|fits)", r"(bleeding|severe\s+pain).{0,40}pregnan", r"गर्भ.{0,30}खून"],
    },
    {
        "id": "self_harm",
        "label": "Suicidal thoughts / self-harm",
        "patterns": [
            r"suicid", r"kill\s+myself", r"want\s+to\s+die", r"end\s+my\s+life", r"self[-\s]?harm", r"aa?tmahatya",
            r"आत्महत्या", r"मरना\s*चाहत", r"আত্মহত্যা", r"தற்கொலை", r"ఆత్మహత్య",
        ],
    },
    {
        "id": "poison_bite",
        "label": "Poisoning / snake bite / overdose",
        "patterns": [
            r"snake\s*bite|bitten\s+by\s+(a\s+)?snake", r"poison(ed|ing)?", r"overdose", r"drank\s+(pesticide|insecticide|kerosene)",
            r"saa?np\s*ne\s*kaat", r"zeher|zahar", r"सा(ँ|ं)प\s*ने\s*काट", r"ज़हर|जहर", r"সাপে\s*কামড়", r"বিষ", r"பாம்பு\s*கடி", r"விஷம்", r"పాము\s*కాటు", r"విషం",
        ],
    },
    {
        "id": "meningitis",
        "label": "High fever with stiff neck or confusion",
        "patterns": [r"stiff\s+neck", r"fever.{0,40}(confus|drowsy|not\s+responding)", r"(confus|drowsy).{0,40}fever"],
    },
    {
        "id": "infant",
        "label": "Danger signs in a young infant",
        "patterns": [r"(baby|infant|newborn).{0,40}(not\s+feeding|not\s+breast\s*feeding|blue|limp|fever|fits)"],
    },
    {
        "id": "trauma",
        "label": "Major injury / burns / accident",
        "patterns": [r"(severe|major|bad)\s+(burn|injur)", r"road\s+accident", r"head\s+injury", r"fell\s+from\s+(height|tree|roof)"],
    },
]

# Turn the pattern text into compiled regex objects once, when the app starts.
for flag in RED_FLAGS:
    flag["compiled"] = [re.compile(p, re.IGNORECASE) for p in flag["patterns"]]

# The "Is any of this happening right now?" boxes in the app use these ids.
EMERGENCY_CHECKBOXES = {"chest_pain", "breathing", "stroke", "unconscious", "bleeding", "self_harm", "poison_bite"}

# "no chest pain" or "not breathless" should NOT trigger. We look at the few
# words just before the match for a negative word...
NEGATION_BEFORE = re.compile(r"\b(no|not|never|without|denies|nahi|nahin)\s+(\w+\s+){0,2}$", re.IGNORECASE)
# ...and, for Hindi, just after it ("सीने में दर्द नहीं है" = "no chest pain").
NEGATION_AFTER = re.compile(r"^\s*(नहीं|nahi|nahin)", re.IGNORECASE)


def _is_negated(text: str, start: int, end: int) -> bool:
    before = text[max(0, start - 30):start]
    after = text[end:end + 12]
    return bool(NEGATION_BEFORE.search(before) or NEGATION_AFTER.search(after))


def detect_red_flags(text: str = "", checkboxes: list[str] | None = None) -> list[dict]:
    """
    Return a list of red flags found, e.g.
    [{"id": "chest_pain", "label": "Chest pain / pressure", "matched": "chest pain"}]
    An empty list means no emergency signs were found.
    """
    found = {}
    text = text or ""

    for flag in RED_FLAGS:
        for pattern in flag["compiled"]:
            for match in pattern.finditer(text):
                if _is_negated(text, match.start(), match.end()):
                    continue
                found[flag["id"]] = {"id": flag["id"], "label": flag["label"], "matched": match.group(0)}
                break
            if flag["id"] in found:
                break

    # Boxes the patient ticked count as red flags on their own.
    for box in checkboxes or []:
        if box in EMERGENCY_CHECKBOXES and box not in found:
            label = next((f["label"] for f in RED_FLAGS if f["id"] == box), box)
            found[box] = {"id": box, "label": label, "matched": "(ticked in the form)"}

    return list(found.values())
