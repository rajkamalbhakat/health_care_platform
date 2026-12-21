danger_signs = ["chest pain", "breathlessness", "unconscious",
                "seizure", "heavy bleeding", "snake bite"]
symptoms = []

# Collect symptoms until "done"
while True:
    answer = input("Symptom (type 'done' to finish): ").strip().lower()
    if answer == "done":
        break
    if answer == "":
        continue          # skip empty input, ask again
    symptoms.append(answer)

# Numbered list and count
for number, s in enumerate(symptoms, start=1):
    print(f"{number}. {s}")
print(f"You reported {len(symptoms)} symptoms")

# Red-flag check
found = False
for s in symptoms:
    if s in danger_signs:
        print(f"🚨 EMERGENCY: {s} - call 108 now")
        found = True

if not found:
    print("No emergency signs. A doctor will review your case.")