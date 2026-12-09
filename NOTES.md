# Pulse Fitness Nepal — Engineering Notes

## 1. Approach

The goal was to improve the multilingual customer-support chatbot while reducing provider calls and token usage.

The optimized implementation focuses on three areas:

- **Deterministic lead extraction:** Replaced model-based extraction with regex-based extraction for customer names, phone numbers, and preferred branches. Added support for Nepali digits, Devanagari text, and Romanized Nepali.
- **Knowledge-base retrieval:** Improved multilingual query normalization and keyword-based retrieval. Introduced line-boundary chunking to prevent important information, such as pricing table rows, from being split across chunks. Added pricing-intent boosting to retrieve branch-specific surcharges alongside general membership prices.
- **Provider efficiency:** Reduced the optimized pipeline to one provider call per inbound message by handling lead extraction locally and reserving the provider call for response generation.

## 2. Evaluation Results

The following results were obtained using the mock evaluation harness.

| Metric | Original baseline | Optimized |
|---|---:|---:|
| Name extraction precision/recall | 0% / 0% | 100% / 100% |
| Phone extraction precision/recall | 0% / 0% | 100% / 100% |
| Branch extraction precision/recall | 0% / 0% | 100% / 100% |
| Document retrieval recall | 55.9% | 59.3% |
| Conversation hit rate | 75% | 75% |
| Provider calls per message | 4.00 | 1.00 |
| Total tokens | 76,829 | 63,473 |
| Tokens per message | 1,280.5 | 1,057.9 |

### Key improvements

- Reduced provider calls by **75%**.
- Reduced total token usage by approximately **17.4%**.
- Improved labelled lead-extraction precision and recall to **100%**.
- Improved document retrieval recall by **3.4 percentage points**.

Mock latency measurements are not representative of real provider latency. Groundedness, refusal quality, language/script matching, and provider cost were not measured by the mock evaluator.

## 3. Real-Provider Validation

The optimized implementation was also tested using OpenRouter's `openrouter/free` model.

During testing, a pricing query exposed a retrieval issue: fixed-character chunking split the Premium pricing table row, separating the plan name from its price.

This was addressed by:
- Changing chunking to respect line boundaries.
- Allowing multiple relevant chunks from the same document.
- Boosting retrieval of branch-surcharge sections for pricing-related queries.

Selected real-provider tests subsequently produced the expected results:

- General membership pricing included the Jhamsikhel Premium surcharge.
- Jhamsikhel Premium pricing was correctly calculated as NPR 9,000 per month (NPR 8,500 base price + NPR 500 surcharge).
- The NPR 1,000 registration fee and its 12-month-plan waiver were correctly explained.
- Each tested inbound message used one provider call.

This was a limited validation using selected conversations, not a full real-provider evaluation of the dataset.

## 4. Dataset Quality Finding

One labelled example contained an incorrect phone-number annotation:

- **Conversation:** `c009`
- **Message:** `Order id 7781920334 - I paid yesterday but my membership still shows inactive.`
- **Issue:** The label treated the order ID as a customer phone number.
- **Correction:** The expected phone field was changed to null.

This prevents an order identifier from being incorrectly counted as a phone-number extraction target.

## 5. Deliberate Design Decisions

Lead extraction was moved out of the language model because the fields have structured formats and can be extracted deterministically.

On the labelled evaluation set, this achieved 100% precision and recall while reducing provider calls from four to one per message.

A provider call was retained for response generation because customer-support replies require natural-language understanding and multilingual generation.

The retrieval system remains keyword-based rather than semantic. This keeps the implementation simple and inexpensive, but may miss relevant documents when users phrase questions in unexpected ways.

## 6. Limitations and Future Improvements

With additional development time, I would:

- Expand the evaluation dataset with native-speaker-reviewed English, Romanized Nepali, and Devanagari examples.
- Introduce semantic retrieval or reranking and compare it against keyword retrieval.
- Evaluate groundedness, refusal correctness, and language/script matching across the full dataset.
- Measure real-provider latency, token usage, and cost across all conversations.
- Add more tests for ambiguous names, phone numbers, order IDs, and branch references.
- Validate the chatbot against additional pricing and policy edge cases.

## 7. Reproduction

Activate the virtual environment and install dependencies:

```powershell
pip install -r requirements.txt
```

Run the evaluation:

```powershell
python evaluate.py
```

Run the focused tests:

```powershell
python test_extraction.py
python test_retrieval.py
```

Run the original and optimized implementations in mock mode:

```powershell
python baseline_original.py --mock --out results/baseline_outputs.jsonl
python baseline_optimized.py --mock --out results/optimized_outputs.jsonl
```

Real-provider execution requires the appropriate provider configuration in `.env`.

## 8. AI Assistance Disclosure

ChatGPT was used to assist with debugging, code suggestions, test interpretation, and documentation. The implementation was reviewed and tested by the candidate.