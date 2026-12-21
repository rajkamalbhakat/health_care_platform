name = input("Enter your name: ")
age = int(input("Enter your age: "))
temp= float(input("Enter your body temperature in Celsius: "))

#age group classification
if age < 18:
    print(name,"is a child.")
elif age < 60:
    print(f"{name} is an adult")
else:
    print(f"{name} is a senior citizen")

#fever level
if temp >= 39.4:
    print("very high fever")
elif temp >= 38.0:
    print("high fever") 
else:
    print("normal temperature")

# Bonus: Red flag
if age < 5 and temp >= 38.0:
    print("Red flag: Child under 5 with fever. Seek medical attention immediately.")    



