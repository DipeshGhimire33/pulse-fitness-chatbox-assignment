#!/usr/bin/env python3
"""
Baseline reply engine for the Pulse Fitness Nepal support bot.

This code works. It is also the thing you are being asked to replace.

It is a faithful, simplified copy of a real production shape: five provider
calls per inbound message, naive retrieval, full conversation history pasted
into every prompt, and token usage summed into a single number per message so
that nobody can tell which step costs what.

Please read it before you change anything, and run it before you change
anything. The numbers it prints are the numbers you have to beat.

Usage:
    python baseline.py --mock                 # no API key needed, fake replies
    python baseline.py                        # full run, 60 messages
    python baseline.py --limit 5              # first 5 messages
    python baseline.py --out results/baseline_outputs.jsonl
"""

from __future__ import annotations

import argparse
import json
import os
import re
import statistics
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

from extraction import extract_leads

ROOT = Path(__file__).parent
KB_DIR = ROOT / "kb"
CONVERSATIONS = ROOT / "conversations.jsonl"

# Hardcoded on purpose. There is no routing and no fallback.
OPENAI_MODEL = "gpt-4o"
ANTHROPIC_MODEL = "claude-sonnet-5-5"

MAX_REPLY_CHARS = 300


# --------------------------------------------------------------------------
# Provider plumbing
# --------------------------------------------------------------------------

@dataclass
class Usage:
    """Track total token usage and attribute it to individual steps."""
    total_tokens: int = 0
    calls: int = 0
    steps: dict = None

    def __post_init__(self):
        if self.steps is None:
            self.steps = {}

    def add(self, n: int, step: str = "unspecified") -> None:
        self.total_tokens += n
        self.calls += 1

        if step not in self.steps:
            self.steps[step] = {
                "tokens": 0,
                "calls": 0,
            }

        self.steps[step]["tokens"] += n
        self.steps[step]["calls"] += 1


class Provider:
    """Thin wrapper over whichever SDK you have a key for."""

    def __init__(self, mock: bool = False) -> None:
        self.mock = mock
        self.name = "mock"
        self.model = "mock"

        if mock:
            return

        requested = os.environ.get("PROVIDER", "").strip().lower()

        has_openrouter = bool(os.environ.get("OPENROUTER_API_KEY"))
        has_openai = bool(os.environ.get("OPENAI_API_KEY"))
        has_anthropic = bool(os.environ.get("ANTHROPIC_API_KEY"))

        if requested == "openrouter":
            if not has_openrouter:
                sys.exit("PROVIDER=openrouter but OPENROUTER_API_KEY is not set.")

            from openai import OpenAI

            self.name = "openrouter"
            self.model = os.environ.get(
            "OPENROUTER_MODEL",
            "google/gemini-2.5-flash"
            )
            self._client = OpenAI(
            base_url="https://openrouter.ai/api/v1",
            api_key=os.environ["OPENROUTER_API_KEY"],
            )

        elif requested == "openai" or (not requested and has_openai):
            if not has_openai:
                sys.exit("PROVIDER=openai but OPENAI_API_KEY is not set.")

            from openai import OpenAI

            self.name = "openai"
            self.model = os.environ.get("OPENAI_MODEL", OPENAI_MODEL)
            self._client = OpenAI()

        elif requested == "anthropic" or (not requested and has_anthropic):
            if not has_anthropic:
                sys.exit("PROVIDER=anthropic but ANTHROPIC_API_KEY is not set.")

            import anthropic

            self.name = "anthropic"
            self.model = os.environ.get("ANTHROPIC_MODEL", ANTHROPIC_MODEL)
            self._client = anthropic.Anthropic()

        else:
            sys.exit(
                "No provider key found. Set OPENROUTER_API_KEY, OPENAI_API_KEY, "
                "or ANTHROPIC_API_KEY, or run with --mock."
            )

    def complete(
        self,
        prompt: str,
        usage: Usage,
        temperature: float = 0.7,
        step: str = "reply_generation",) -> str:
        if self.mock:
            usage.add(_approx_tokens(prompt) + 40, step=step)
            return _mock_reply(prompt)

        if self.name in ("openai", "openrouter"):
            resp = self._client.chat.completions.create(
            model=self.model,
            temperature=temperature,
            messages=[{"role": "user", "content": prompt}],
             )
            usage.add(
            resp.usage.total_tokens if resp.usage else 0,
            step=step,
            )
            return (resp.choices[0].message.content or "").strip()

        resp = self._client.messages.create(
            model=self.model,
            max_tokens=1024,
            temperature=temperature,
            messages=[{"role": "user", "content": prompt}],
        )
        usage.add(
        resp.usage.input_tokens + resp.usage.output_tokens,
        step=step,
     )
        return "".join(
        b.text for b in resp.content if b.type == "text"
        ).strip()


def _approx_tokens(text: str) -> int:
    return max(1, len(text) // 4)


_DEVANAGARI = re.compile(r"[ऀ-ॿ]")


def _mock_reply(prompt: str) -> str:
    """Just enough shape that the pipeline runs end to end without a key.

    The mock is crude, but it does branch on script, so a --mock run gives you
    a realistic count of how many provider calls this pipeline would make.
    """
    if '"phone"' in prompt:
        return '{"name": null, "phone": null, "preferred_branch": null}'
    if "Reply with only the language name" in prompt:
        return "nepali" if _DEVANAGARI.search(prompt) else "english"
    if "Rewrite the reply" in prompt or "Translate the reply" in prompt:
        return "[mock rewrite] " + prompt[-120:].replace(chr(10), " ")
    return (
        "[mock reply] This is a placeholder answer produced without an API call. "
        "It is intentionally longer than the 300 character limit so the brevity "
        "rewrite step fires, which is what happens on most real replies from "
        "this baseline too. Replace this pipeline with something you would be "
        "willing to defend in a production review."
    )


# --------------------------------------------------------------------------
# Naive retrieval: whole-document keyword overlap, no normalisation
# --------------------------------------------------------------------------

def load_kb() -> list[tuple[str, str]]:
    docs = []
    for path in sorted(KB_DIR.glob("*.md")):
        docs.append((path.name, path.read_text(encoding="utf-8")))
    return docs


def chunk(text: str, size: int = 800) -> list[str]:
    lines = text.splitlines()

    chunks = []
    current_lines = []
    current_size = 0

    for line in lines:
        line_size = len(line) + 1

        if current_lines and current_size + line_size > size:
            chunks.append("\n".join(current_lines))
            current_lines = []
            current_size = 0

        current_lines.append(line)
        current_size += line_size

    if current_lines:
        chunks.append("\n".join(current_lines))

    return chunks or [""]


_WORD = re.compile(r"[A-Za-z0-9_]+|[\u0900-\u097F]+")

def normalize_words(text: str) -> set[str]:
    words = {w.lower() for w in _WORD.findall(text)}

    synonyms = {
        # ==========================================
        # BRANCHES AND LOCATIONS
        # ==========================================
        "branches": "location",
        "branch": "location",
        "locations": "location",
        "location": "location",
        "addresses": "location",
        "address": "location",
        "kaha": "location",
        "kata": "location",
        "thau": "location",
        "sakha": "location",
        "\u0936\u093e\u0916\u093e": "location",
        "\u0915\u0939\u093e\u0901": "location",
        "\u0920\u093e\u0909\u0901": "location",

        # ==========================================
        # OPENING HOURS AND SCHEDULES
        # ==========================================
        "hours": "hours",
        "timing": "hours",
        "timings": "hours",
        "schedule": "hours",
        "schedules": "hours",
        "opening": "hours",
        "closing": "hours",
        "baje": "hours",
        "khulcha": "hours",
        "samaya": "hours",
        "samma": "hours",
        "\u0938\u092e\u092f": "hours",
        "\u092c\u091c\u0947": "hours",

        # ==========================================
        # MEMBERSHIP AND PLANS
        # ==========================================
        "membership": "plan",
        "memberships": "plan",
        "plan": "plan",
        "plans": "plan",
        "package": "plan",
        "packages": "plan",
        "subscription": "plan",
        "subscriptions": "plan",
        "liyeko": "plan",
        "plus": "plan",
        "\u0938\u0926\u0938\u094d\u092f\u0924\u093e": "plan",
        "\u092f\u094b\u091c\u0928\u093e": "plan",

        # ==========================================
        # PRICING
        # ==========================================
        "prices": "pricing",
        "price": "pricing",
        "pricing": "pricing",
        "cost": "pricing",
        "costs": "pricing",
        "fees": "pricing",
        "fee": "pricing",
        "charges": "pricing",
        "charge": "pricing",
        "monthly": "monthly",
        "month": "monthly",
        "months": "monthly",
        "mahina": "monthly",
        "masik": "monthly",
        "\u092e\u0939\u093f\u0928\u093e": "monthly",
        "\u092e\u093e\u0938\u093f\u0915": "monthly",
        "\u092e\u0942\u0932\u094d\u092f": "pricing",
        "\u0936\u0941\u0932\u094d\u0915": "pricing",

        # ==========================================
        # PAYMENTS AND PAYMENT METHODS
        # ==========================================
        "payment": "payment",
        "payments": "payment",
        "method": "payment_method",
        "methods": "payment_method",
        "paymentmethod": "payment_method",
        "paymentmethods": "payment_method",
        "paisa": "payment",
        "rupaiya": "payment",
        "kasari": "payment_method",
        "tarika": "payment_method",
        "madhyam": "payment_method",
        "tirne": "payment",
        "tirna": "payment",
        "tiru": "payment",
        "tirnu": "payment",
        "swikar": "accepted",
        "swikaar": "accepted",



        # Payment providers
        "esewa": "esewa",
        "khalti": "khalti",
        "fonepay": "fonepay",
        "visa": "card",
        "mastercard": "card",
        "card": "card",
        "cash": "cash",
        "nagad": "cash",
        "nagadh": "cash",
        "bank": "bank",
        "transfer": "bank",
        "cheque": "cheque",
        "check": "cheque",

        # Devanagari payment terms
        "\u092d\u0941\u0915\u094d\u0924\u093e\u0928\u0940": "payment",
        "\u092d\u0941\u0915\u094d\u0924\u093e\u0928\u0940\u0915\u093e": "payment",
        "\u092e\u093e\u0927\u094d\u092f\u092e": "payment_method",
        "\u092e\u093e\u0927\u094d\u092f\u092e\u092c\u093e\u091f": "payment_method",
        "\u092e\u093e\u0927\u094d\u092f\u092e\u092e\u093e": "payment_method",
        "\u0938\u094d\u0935\u0940\u0915\u093e\u0930": "accepted",
        "\u0928\u0917\u0926": "cash",
        "\u0915\u093e\u0930\u094d\u0921": "card",
        "\u092c\u0948\u0902\u0915": "bank",
        "\u092c\u0948\u0902\u0915\u0915\u094b": "bank",
        "\u0930\u0915\u092e": "payment",
        "\u0916\u093e\u0924\u093e": "bank",
        "\u0916\u093e\u0924\u093e\u092e\u093e": "bank",
        "\u0938\u094d\u0925\u093e\u0928\u093e\u0928\u094d\u0924\u0930\u0923": "bank",
        "\u0915\u093e\u0909\u0928\u094d\u091f\u0930\u092e\u093e": "cash",
        "\u092b\u094b\u0928\u092a\u0947": "fonepay",
        "\u092d\u093f\u0938\u093e": "card",
        "\u092e\u093e\u0938\u094d\u091f\u0930\u0915\u093e\u0930\u094d\u0921": "card",
        "\u0907\u0938\u0947\u0935\u093e": "esewa",
        "\u0916\u0932\u094d\u0924\u0940": "khalti",
        "\u0915\u0938\u0930\u0940": "payment_method",

        # ==========================================
        # CANCELLATION AND REFUNDS
        # ==========================================
        "cancel": "cancellation",
        "cancelling": "cancellation",
        "canceled": "cancellation",
        "cancelled": "cancellation",
        "cancellation": "cancellation",
        "refund": "refund",
        "refunds": "refund",
        "refundable": "refund",
        "firta": "refund",
        "\u092b\u093f\u0930\u094d\u0924\u093e": "refund",

        # ==========================================
        # FACILITIES AND AMENITIES
        # ==========================================
        "facilities": "amenities",
        "facility": "amenities",
        "amenity": "amenities",
        "amenities": "amenities",
        "suvidha": "amenities",
        "subidha": "amenities",
        "\u0938\u0941\u0935\u093f\u0927\u093e": "amenities",

        # ==========================================
        # PARKING
        # ==========================================
        "parking": "parking",
        "park": "parking",
        "\u092a\u093e\u0930\u094d\u0915\u093f\u0919": "parking",

        # ==========================================
        # WOMEN-ONLY HOURS
        # ==========================================
        "women": "women",
        "woman": "women",
        "female": "women",
        "ladies": "women",
        "mahila": "women",
        "mahilaharu": "women",
        "\u092e\u0939\u093f\u0932\u093e": "women",
        "\u092e\u0939\u093f\u0932\u093e\u0939\u0930\u0942": "women",

        # ==========================================
        # CLASSES AND ACTIVITIES
        # ==========================================
        "classes": "class",
        "class": "class",
        "yoga": "yoga",
        "boxing": "boxing",
        "training": "training",
        "trainer": "training",
        "trainers": "training",
        "personal": "personal",
        "sauna": "sauna",
        "chalauna": "sauna",
        "\u092f\u094b\u0917": "yoga",
        "\u092c\u0915\u094d\u0938\u093f\u0919": "boxing",
        "\u0938\u094c\u0928\u093e": "sauna",
        "\u092a\u094d\u0930\u094b\u091f\u093f\u0928": "protein",
        "\u092a\u093e\u0909\u0921\u0930": "powder",

        # ==========================================
        # FREE TRIALS
        # ==========================================
        "trials": "trial",
        "trial": "trial",
        "free": "free",
        "nishulka": "free",
        "\u0928\u093f\u0903\u0936\u0941\u0932\u094d\u0915": "free",
        "\u092a\u0930\u0940\u0915\u094d\u0937\u0923": "trial",

        # ==========================================
        # JOINING AND AGE / HEALTH POLICY
        # ==========================================
        "joining": "eligibility",
        "join": "eligibility",
        "eligible": "eligibility",
        "eligibility": "eligibility",
        "rules": "policy",
        "rule": "policy",
        "policy": "policy",
        "age": "age",
        "minimum": "age",
        "guardian": "guardian",
        "consent": "consent",
        "health": "health",
        "medical": "health",
        "pregnant": "pregnancy",
        "pregnancy": "pregnancy",

        # ==========================================
        # BRANCH NAMES
        # ==========================================
        "jhamsikhel": "jhamsikhel",
        "\u091d\u092e\u094d\u0938\u093f\u0916\u0947\u0932": "jhamsikhel",
    }

    stop_words = {
        "hi", "hello", "hey", "how", "much", "is",
        "the", "a", "an", "i", "we", "you", "my",
        "do", "does", "what", "when", "where",
        "can", "could", "please", "and", "or",
        "of", "for", "to", "in", "on", "with",
        "are", "your", "gym", "gyms", "have",
        "tapai", "ko", "cha", "kun", "ma", "lai",
    }

    return {
        synonyms.get(word, word)
        for word in words
        if word not in stop_words
    }

# English and Nepali knowledge-base documents covering the same topics
DOCUMENT_GROUPS = {
    "membership-pricing": [
        "04-membership-pricing.md",
        "05-mulya-suchi-ne.md",
    ],
    "opening-hours":[
        "03-opening-hours.md",
        "06-samaya-ne.md"
    ],
    "personal-training":[
        "11-personal-training.md",
        "12-vyaktigat-prashikshan-ne.md"
        ],
    "women-only-hours":[
        "22-women-only-hours.md",
        "23-mahila-samaya-ne.md"
        ],
    "free-trial": [
        "07-free-trial.md",
        "08-nishulka-parikshan-ne.md",
    ],
    "payment-methods": [
        "13-payment-methods.md",
        "14-bhuktani-ne.md",
    ],
    "cancellation-refund": [
        "16-cancellation-refund.md",
        "17-rad-ra-firta-ne.md",
    ],
}

def get_document_group(filename: str):
    for group, filenames in DOCUMENT_GROUPS.items():
        if filename in filenames:
            return group
    return None

def retrieve(query: str, kb: list[tuple[str, str]], top_k: int = 5) -> list[str]:
    q = normalize_words(query)

    pricing_intent = any(
        term in query.lower()
        for term in ("price", "pricing", "cost", "membership", "monthly", "fee", "plan")
    )
    scored = []

    for name, text in kb:
        for i, c in enumerate(chunk(text)):
            words = normalize_words(c)
            overlap = len(q & words)

            if overlap == 0:
                continue

            score = overlap

            if pricing_intent and "branch surcharge" in c.lower():
                score += 10

            scored.append(
                (score, f"[{name}#{i}]\n{c}")
            )

    scored.sort(key=lambda x: x[0], reverse=True)

    results = []
    doc_counts = {}

    for score, content in scored:
        doc_name = content.split("#")[0].strip("[")

        if doc_counts.get(doc_name, 0) < 2:
            results.append(content)
            doc_counts[doc_name] = doc_counts.get(doc_name, 0) + 1

        if len(results) >= top_k:
            break

    return results


# --------------------------------------------------------------------------
# Prompts
# --------------------------------------------------------------------------

EXTRACT_PROMPT = """You are a data extraction assistant.
Extract the customer's details from the message below.
Return JSON only: {"name": "<name or null>", "phone": "<number or null>", "preferred_branch": "<Thamel|Baluwatar|Jhamsikhel or null>"}

Conversation so far:
%s

Customer message: %s
"""

LANGUAGE_PROMPT = """What language is this message written in?
Reply with only the language name in lowercase, nothing else.

Message: %s
"""

REPLY_PROMPT = """You are a customer support assistant for Pulse Fitness Nepal.

Answer the customer's question using ONLY the supplied knowledge base.

STRICT RULES:
1. Never invent business information, prices, facilities, policies, or opening hours.
2. If the knowledge base does not contain the answer, clearly say you do not have that information.
3. Do not make unsupported assumptions.
4. Reply in the same language and script as the customer's latest message:
   - English: English.
   - Nepali Devanagari: Nepali Devanagari.
   - Romanized Nepali: Romanized Nepali.
   - Mixed input: follow the dominant language and script.
5. Keep the reply friendly, concise, and under 300 characters.
6. Use conversation history only when relevant.
7. Do not claim that prices are identical across branches unless the knowledge base explicitly confirms that there are no branch-specific surcharges. Always mention relevant branch-specific pricing exceptions when discussing membership prices.

Knowledge base:
%s

Conversation so far:
%s

Customer message: %s

Reply:
"""

TRANSLATE_PROMPT = """Translate the reply below into %s. Output only the translation.

Reply: %s
"""


# --------------------------------------------------------------------------
# Pipeline
# --------------------------------------------------------------------------

@dataclass
class Contact:
    name: str | None = None
    phone: str | None = None
    preferred_branch: str | None = None

    def as_dict(self) -> dict:
        return {
            "name": self.name,
            "phone": self.phone,
            "preferred_branch": self.preferred_branch,
        }


@dataclass
class Conversation:
    history: list[dict] = field(default_factory=list)
    contact: Contact = field(default_factory=Contact)


def format_history(history: list[dict]) -> str:
    # The whole history, every time, in every call.
    return "\n".join(f"{m['role']}: {m['text']}" for m in history) or "(none)"


def extract_fields(provider: Provider, conversation: Conversation, message: str, usage: Usage) -> dict:
    prompt = EXTRACT_PROMPT % (format_history(conversation.history), message)
    raw = provider.complete(prompt, usage, temperature=0.7)
    try:
        return json.loads(raw)
    except Exception:  # noqa: BLE001
        return {}


def detect_language(provider: Provider, message: str, usage: Usage) -> str:
    return provider.complete(LANGUAGE_PROMPT % message, usage).lower().strip(" .")


def generate_reply(provider: Provider, context: list[str], conversation: Conversation, message: str, usage: Usage) -> str:
    prompt = REPLY_PROMPT % (
        "\n\n".join(context) if context else "(no documents matched)",
        format_history(conversation.history),
        message,
    )
    return provider.complete(prompt, usage)


def handle_message(provider: Provider, kb: list[tuple[str, str]], conversation: Conversation, message: str) -> dict:
    usage = Usage()
    t0 = time.perf_counter()

    fields = extract_leads(message)
    # Written straight through, with no validation and no guard on overwrite.
    for key in ("name", "phone", "preferred_branch"):
        value = fields.get(key)
        if value:
            setattr(conversation.contact, key, value)

        context = retrieve(message, kb)
    reply = generate_reply(provider, context, conversation, message, usage)

    # Detect the input script without using an AI provider call.
    if any("\u0900" <= char <= "\u097F" for char in message):
        language = "nepali_devanagari"
    else:
        language = "english_or_romanized_nepali"

    return {
    "reply": reply,
    "lead_fields": conversation.contact.as_dict(),
    "detected_language": language,
    "retrieved": [c.split("\n", 1)[0] for c in context],
    "total_tokens": usage.total_tokens,
    "provider_calls": usage.calls,
    "usage_by_step": usage.steps,
    "latency_s": round(time.perf_counter() - t0, 3),
    }


# --------------------------------------------------------------------------
# Runner
# --------------------------------------------------------------------------

def main() -> None:
    ap = argparse.ArgumentParser(description="Run the baseline over conversations.jsonl")
    ap.add_argument("--mock", action="store_true", help="run without an API key")
    ap.add_argument("--limit", type=int, default=0, help="only the first N messages")
    ap.add_argument("--out", default="results/baseline_outputs.jsonl")
    args = ap.parse_args()

    provider = Provider(mock=args.mock)
    kb = load_kb()
    records = [json.loads(line) for line in CONVERSATIONS.read_text(encoding="utf-8").splitlines() if line.strip()]
    if args.limit:
        records = records[: args.limit]

    out_path = ROOT / args.out
    out_path.parent.mkdir(parents=True, exist_ok=True)

    results = []
    with out_path.open("w", encoding="utf-8", newline="\n") as fh:
        for i, rec in enumerate(records, 1):
            conversation = Conversation(history=list(rec.get("history") or []))
            result = handle_message(provider, kb, conversation, rec["message"])
            result["id"] = rec["id"]
            results.append(result)
            fh.write(json.dumps(result, ensure_ascii=False) + "\n")
            print(f"[{i}/{len(records)}] {rec['id']}  "
                  f"calls={result['provider_calls']}  "
                  f"tokens={result['total_tokens']}  "
                  f"{result['latency_s']}s")

    calls = [r["provider_calls"] for r in results]
    tokens = [r["total_tokens"] for r in results]
    lat = sorted(r["latency_s"] for r in results)

    print()
    print(f"provider      : {provider.name} / {provider.model}")
    print(f"messages      : {len(results)}")
    print(f"provider calls: {sum(calls)} total, {statistics.mean(calls):.2f} per message")
    print(f"tokens        : {sum(tokens)} total, {statistics.mean(tokens):.0f} per message")
    print(f"latency       : mean {statistics.mean(lat):.2f}s, "
          f"p95 {lat[max(0, int(0.95 * len(lat)) - 1)]:.2f}s")

    # Aggregate token usage and calls by step across all messages.
    step_totals = {}
    for result in results:
        for step, data in result.get("usage_by_step", {}).items():
            if step not in step_totals:
                step_totals[step] = {"tokens": 0, "calls": 0}
            step_totals[step]["tokens"] += data["tokens"]
            step_totals[step]["calls"] += data["calls"]

    print("\nUsage by step:")
    for step, data in step_totals.items():
        print(f"  {step:20s}: {data['calls']} calls, {data['tokens']} tokens")

    print("\nCost: unknown until real provider pricing is configured.")
    print(f"\nWrote {out_path}")


if __name__ == "__main__":
    main()
