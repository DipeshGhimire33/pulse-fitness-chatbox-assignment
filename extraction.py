import re
import unicodedata

# Convert Nepali digits into English digits
NEPALI_DIGITS = "०१२३४५६७८९"
ENGLISH_DIGITS = "0123456789"

DIGIT_TRANSLATION = str.maketrans(
    NEPALI_DIGITS,
    ENGLISH_DIGITS
)


def normalize_text(text):
    """Normalize text and convert Nepali digits to English."""

    text = unicodedata.normalize("NFKC", text)
    text = text.translate(DIGIT_TRANSLATION)

    return text.strip().lower()


# ------------------------------------------------
# 1. Extract phone number
# ------------------------------------------------

def extract_phone(message):
    text = normalize_text(message)

    # First, find standard Nepali mobile numbers
    matches = re.findall(
        r'(?<!\d)(?:\+?977[\s-]?)?9(?:[\s-]*\d){9}(?!\d)',
        text
    )

    if matches:
        phone = re.sub(r'[\s-]', '', matches[0])

        if phone.startswith("+977"):
            phone = phone[4:]
        elif phone.startswith("977") and len(phone) == 13:
            phone = phone[3:]

        if re.fullmatch(r'9\d{9}', phone):
            return phone

    # Support spoken Nepali digits in romanized text
    digit_words = {
        "sunya": "0",
        "ek": "1",
        "dui": "2",
        "do": "2",
        "tin": "3",
        "teen": "3",
        "char": "4",
        "chaar": "4",
        "panch": "5",
        "paanch": "5",
        "chha": "6",
        "saat": "7",
        "sat": "7",
        "aath": "8",
        "nau": "9"
    }

    words = re.findall(r'[a-z]+', text)

    if "number" in words:
        digits = [
            digit_words[word]
            for word in words
            if word in digit_words
        ]

        if len(digits) >= 10:
            phone = "".join(digits[:10])

            if re.fullmatch(r'9\d{9}', phone):
                return phone

    return None


# ------------------------------------------------
# 2. Extract preferred gym branch
# ------------------------------------------------

BRANCHES = {
    "thamel": "Thamel",
    "थमेल": "Thamel",

    "baluwatar": "Baluwatar",
    "बालुवाटार": "Baluwatar",

    "jhamsikhel": "Jhamsikhel",
    "झम्सिखेल": "Jhamsikhel"
}


def extract_branch(message):
    text = normalize_text(message)

    for keyword, branch in BRANCHES.items():
        if keyword in text:
            return branch

    return None


# ------------------------------------------------
# 3. Extract customer name
# ------------------------------------------------

def extract_name(message):
    text = message.strip()

    # English and romanized Nepali names
    patterns = [
    r"(?i:my name is)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)",
    r"(?i:i am)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)",
    r"(?i:i'm)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)",
    r"(?i:mero naam)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)",
    r"(?i:naam)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)",
]

    invalid_names = {
        "moving", "looking", "going", "planning",
        "interested", "joining", "travelling"
    }

    for pattern in patterns:
        match = re.search(pattern, text)

        if match:
            name = " ".join(part.capitalize() for part in match.group(1).split())

            if name.lower() not in invalid_names:
                return name

    # Nepali-script names
    nepali_pattern = r"मेरो नाम\s+([\u0900-\u097F]+(?:\s+[\u0900-\u097F]+)?)"

    match = re.search(nepali_pattern, text)

    if match:
        return match.group(1).strip().rstrip("।.,!?")

    return None


# ------------------------------------------------
# 4. Extract all lead information
# ------------------------------------------------

def extract_leads(message):

    return {
        "name": extract_name(message),
        "phone": extract_phone(message),
        "preferred_branch": extract_branch(message)
    }


# ------------------------------------------------
# 5. Test our extraction engine
# ------------------------------------------------

if __name__ == "__main__":

    test_messages = [

        "My name is Ram. My number is 9812345678. I prefer Thamel.",

        "Namaste, mero naam Sita ho. Mero number ९८१२३४५६७८ ho. Jhamsikhel branch.",

        "I am Hari. I want to join Baluwatar.",

        "Can you tell me the membership price?"
    ]

    for message in test_messages:

        print("\nMessage:", message)

        result = extract_leads(message)

        print("Extracted:", result)