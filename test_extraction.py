import json
from extraction import extract_leads

total = 0
correct = 0
errors = []

with open("conversations.jsonl", "r", encoding="utf-8") as file:
    for line in file:
        conversation = json.loads(line)

        message = conversation["message"]
        expected = conversation["expected_lead_fields"]

        actual = extract_leads(message)

        total += 1

        if actual == expected:
            correct += 1
        else:
            errors.append({
                "id": conversation["id"],
                "message": message,
                "expected": expected,
                "actual": actual
            })

print("=" * 45)
print("LEAD EXTRACTION TEST RESULTS")
print("=" * 45)
print(f"Total conversations: {total}")
print(f"Correct: {correct}")
print(f"Incorrect: {len(errors)}")
print(f"Accuracy: {correct / total * 100:.1f}%")

for error in errors:
    print("\nConversation:", error["id"])
    print("Message:", error["message"])
    print("Expected:", error["expected"])
    print("Actual:", error["actual"])