from baseline_optimized import load_kb, retrieve

kb = load_kb()

test_cases = [
    # General information
    ("Tell me about Pulse Fitness", "01-about.md"),

    # Locations and branches
    ("Where are your gym branches?", "02-locations.md"),

    # Opening hours and schedules
    ("What are your opening hours?", "03-opening-hours.md"),
    ("What time does the gym open and close?", "03-opening-hours.md"),

    # Membership pricing
    ("What are your membership prices?", "04-membership-pricing.md"),
    ("सदस्यता शुल्क कति हो?", "05-mulya-suchi-ne.md"),

    # Free trials
    ("Do you offer free trials?", "07-free-trial.md"),
    ("के निःशुल्क परीक्षण उपलब्ध छ?", "08-nishulka-parikshan-ne.md"),

    # Classes and training
    ("Do you have group classes?", "09-group-classes.md"),
    ("What is the class schedule?", "10-class-schedule.md"),
    ("Do you offer personal training?", "11-personal-training.md"),

    # Payments
    ("What payment methods do you accept?", "13-payment-methods.md"),

    # Membership policies
    ("Can I freeze my membership?", "15-freeze-policy.md"),
    ("How can I cancel my membership?", "16-cancellation-refund.md"),

    # Customer support
    ("How can I contact customer support?", "25-contact.md"),

    ("What facilities does your gym have?", "19-amenities.md"),
    ("Does your gym have parking?", "20-parking.md"),
    ("What are the rules for joining your gym?", "21-age-health-policy.md"),


    (
    "tapai ko gym kaha kaha cha?",
    "02-locations.md"
),
(
    "membership ko price kati ho?",
    "04-membership-pricing.md"
),
(
    "free trial paincha?",
    "07-free-trial.md"
),
(
    "gym kati baje khulcha?",
    "03-opening-hours.md"
),

    # More Romanized Nepali tests
    ("gym ko branch haru kaha chan?", "02-locations.md"),
    ("membership ko mahina ko paisa kati ho?", "04-membership-pricing.md"),
    ("mero paisa firta paincha?", "16-cancellation-refund.md"),
    ("membership kasari cancel garne?", "16-cancellation-refund.md"),
    ("gym ko suvidha haru ke ke chan?", "19-amenities.md"),
    ("parking paincha?", "20-parking.md"),
    ("mahila haru ko lagi kun samaya cha?", "22-women-only-hours.md"),
    ("personal training paincha?", "11-personal-training.md"),
    ("gym ma yoga class cha?", "09-group-classes.md"),

    # More Devanagari Nepali tests
    ("जिम कहाँ कहाँ छ?", "02-locations.md"),
    ("मासिक सदस्यता शुल्क कति हो?", "05-mulya-suchi-ne.md"),
    ("जिम कति बजे खुल्छ?", "06-samaya-ne.md"),
    ("मेरो पैसा फिर्ता पाइन्छ?", "17-rad-ra-firta-ne.md"),
    ("व्यक्तिगत प्रशिक्षण उपलब्ध छ?", "12-vyaktigat-prashikshan-ne.md"),
    ("भुक्तानी कसरी गर्न सकिन्छ?", "14-bhuktani-ne.md"),
    ("महिलाका लागि छुट्टै समय छ?", "23-mahila-samaya-ne.md"),
    ("निःशुल्क परीक्षण पाइन्छ?", "08-nishulka-parikshan-ne.md"),
    ("जिममा पार्किङ सुविधा छ?", "20-parking.md"),
]

passed = 0

print("\nRETRIEVAL TEST RESULTS")
print("=" * 50)

for query, expected_document in test_cases:
    results = retrieve(query, kb)

    found = any(
        expected_document in result
        for result in results
    )

    if found:
        passed += 1
        status = "PASS"
    else:
        status = "FAIL"

    print(f"\n{status}: {query}")
    print(f"Expected: {expected_document}")

    if not found:
        print("Actually retrieved:")
        for result in results:
            print(result.split("\n", 1)[0])

failed = len(test_cases) - passed
accuracy = (passed / len(test_cases)) * 100

print("\n" + "=" * 50)
print(f"Total tests: {len(test_cases)}")
print(f"Passed: {passed}")
print(f"Failed: {failed}")
print(f"Accuracy: {accuracy:.1f}%")