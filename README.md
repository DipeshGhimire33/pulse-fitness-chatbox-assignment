# Pulse Fitness Nepal — Multilingual Customer Support Chatbot

A Python-based multilingual customer-support chatbot for Pulse Fitness Nepal. The project focuses on knowledge-base-grounded responses, lead extraction, and efficient provider usage.

## Features

- Answers customer questions using documents in `kb/`.
- Supports English, Romanized Nepali, and Devanagari.
- Extracts customer name, phone number, and preferred branch.
- Uses deterministic lead extraction to reduce unnecessary model calls.
- Retrieves relevant knowledge-base chunks for response generation.
- Uses one provider call per inbound message in the optimized pipeline.
- Includes a mock evaluation harness and focused tests.

## Project Structure

```text
.
├── kb/                         # Knowledge-base documents
├── results/                    # Evaluation and test outputs
├── baseline_original.py        # Original implementation
├── baseline_optimized.py       # Optimized implementation
├── extraction.py               # Deterministic lead extraction
├── evaluate.py                 # Evaluation harness
├── test_extraction.py           # Lead extraction tests
├── test_retrieval.py            # Retrieval tests
├── conversations.jsonl         # Evaluation dataset
├── business_profile.json       # Business configuration
├── NOTES.md                    # Engineering decisions and findings
├── requirements.txt            # Python dependencies
└── .env.example                # Provider configuration template
```

## Setup

Requires Python 3.10 or newer.

Create and activate a virtual environment:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

Install dependencies:

```powershell
pip install -r requirements.txt
```

## Run Tests

```powershell
python test_extraction.py
python test_retrieval.py
```

## Run Evaluation

```powershell
python evaluate.py
```

The evaluation harness compares the original and optimized implementations using mock mode. It reports lead extraction precision and recall, knowledge-base retrieval, provider calls, token usage, and latency.

## Run the Chatbot

### Mock mode

```powershell
python baseline_optimized.py --mock
```

### Real provider mode

1. Copy `.env.example` to `.env`.
2. Configure your provider and API key in `.env`.
3. Run:

```powershell
python baseline_optimized.py
```

Never commit `.env` or expose API keys.

## Evaluation Summary

The optimized implementation achieved the following results in the mock evaluation:

- 100% precision and recall for labelled lead-extraction fields.
- 59.3% document retrieval recall, compared with 55.9% for the original baseline.
- 75% fewer provider calls.
- Approximately 17.4% fewer total tokens.

See [NOTES.md](NOTES.md) for detailed results, real-provider validation, limitations, and engineering decisions.

## AI Assistance

ChatGPT was used for debugging assistance, code suggestions, test interpretation, and documentation. Implementation and testing were reviewed by the candidate.