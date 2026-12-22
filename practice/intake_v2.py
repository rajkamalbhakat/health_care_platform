DANGER_SIGNS = ["chest pain", "breathlessness", "unconscious",
                "seizure", "heavy bleeding", "snake bite"]


def get_age_group(age):
    """Return child, adult or senior."""
    if age < 18:
        return "child"
    elif age < 60:
        return "adult"
    return "senior"


def collect_symptoms():
    """Ask for symptoms until 'done' and return them as a list."""
    symptoms = []
    while True:
        answer = input("Symptom (type 'done' to finish): ").strip().lower()
        if answer == "done":
            return symptoms
        if answer != "":
            symptoms.append(answer)


def is_emergency(symptoms, age, temp):
    """Return True if the patient needs urgent help."""
    for s in symptoms:
        if s in DANGER_SIGNS:
            return True
    return age < 5 and temp >= 38


def make_patient():
    """Ask the questions and return one patient dictionary."""
    name = input("Name: ").strip()
    age = int(input("Age: "))
    village = input("Village: ").strip()
    temp = float(input("Temperature (°C): "))
    symptoms = collect_symptoms()
    return {
        "name": name,
        "age": age,
        "village": village,
        "temp": temp,
        "symptoms": symptoms,
        "age_group": get_age_group(age),
        "emergency": is_emergency(symptoms, age, temp),
    }


def print_card(patient):
    """Print one patient card."""
    print("\n--- PATIENT CARD ---")
    print(f"Name: {patient['name']} ({patient['age_group']}, {patient['age']} yrs)")
    print(f"Village: {patient['village']}")
    print(f"Temperature: {patient['temp']} °C")
    print(f"Symptoms: {', '.join(patient['symptoms'])}")
    if patient["emergency"]:
        print("🚨 EMERGENCY - call 108 now")
    else:
        print("A doctor will review your case.")


# Main program
patients = []
while True:
    patient = make_patient()
    print_card(patient)
    patients.append(patient)
    again = input("\nAdd another patient? (y/n): ").strip().lower()
    if again != "y":
        break

emergencies = 0
for p in patients:
    if p["emergency"]:
        emergencies += 1

print(f"\nTotal: {len(patients)} patients, {emergencies} emergency")