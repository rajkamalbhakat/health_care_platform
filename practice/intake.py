danger_signs = ["chest pain", "breathlessness", "unconscious",
                "seizure", "heavy bleeding", "snake bite"]

# 1. Basic details
name = input("Name: ").strip()
age = int(input("Age: "))
village = input("Village: ").strip()
temp = float(input("Temperature (°C): "))

# 2. Collect symptoms until "done"
symptoms = []
while True:
    answer = input("Symptom (type 'done' to finish): ").strip().lower()
    if answer == "done":
        break
    if answer == "":
        continue
    symptoms.append(answer)

# 3. Store everything in one dictionary
patient = {
    "name": name,
    "age": age,
    "village": village,
    "temp": temp,
    "symptoms": symptoms,
}

# 4. Add the age group
if age < 18:
    patient["age_group"] = "child"
elif age < 60:
    patient["age_group"] = "adult"
else:
    patient["age_group"] = "senior"

# 5. Add the emergency flag
patient["emergency"] = False
for s in symptoms:
    if s in danger_signs:
        patient["emergency"] = True


# 6. Print the patient card
print("\n--- PATIENT CARD ---")
for key, value in patient.items():
    print(f"{key}: {value}")

if patient["emergency"]:
    print("🚨 EMERGENCY - call 108 now")
else:
    print("A doctor will review your case.")