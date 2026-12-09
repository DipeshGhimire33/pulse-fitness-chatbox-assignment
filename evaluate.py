import argparse
import json
import re
import statistics

FIELDS = ["name", "phone", "preferred_branch"]


def load_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def normalize(value):
    if value is None:
        return None
    return str(value).strip().casefold()


def lead_metrics(dataset, outputs):
    expected = {row["id"]: row.get("expected_lead_fields", {}) for row in dataset}
    actual = {row["id"]: row.get("lead_fields", {}) for row in outputs}

    print("\nLEAD EXTRACTION")
    for field in FIELDS:
        tp = fp = fn = 0

        for cid, labels in expected.items():
            truth = normalize(labels.get(field))
            prediction = normalize(actual.get(cid, {}).get(field))

            if truth and prediction:
                if truth == prediction:
                    tp += 1
                else:
                    fp += 1
                    fn += 1
            elif prediction:
                fp += 1
            elif truth:
                fn += 1

        precision = tp / (tp + fp) if tp + fp else 0
        recall = tp / (tp + fn) if tp + fn else 0

        print(
            f"{field:18} "
            f"precision={precision:.3f} "
            f"recall={recall:.3f} "
            f"(TP={tp}, FP={fp}, FN={fn})"
        )

def retrieval_metrics(dataset, outputs):
    print("\nKB RETRIEVAL")

    dataset_by_id = {row["id"]: row for row in dataset}

    total_expected = 0
    total_found = 0
    conversations_with_hit = 0
    conversations_evaluated = 0

    for output in outputs:
        cid = output["id"]
        source = dataset_by_id.get(cid, {})
        expected = source.get("kb_doc_ids") or []

        if not expected:
            continue

        retrieved = output.get("retrieved", [])

        retrieved_docs = {
            re.sub(r"^\[|\]$", "", item).split("#")[0]
            for item in retrieved
        }

        expected_docs = set(expected)

        found = len(expected_docs & retrieved_docs)

        total_expected += len(expected_docs)
        total_found += found
        conversations_evaluated += 1

        if found:
            conversations_with_hit += 1

    recall = total_found / total_expected if total_expected else 0
    hit_rate = (
        conversations_with_hit / conversations_evaluated
        if conversations_evaluated else 0
    )

    print(f"Conversations evaluated: {conversations_evaluated}")
    print(f"Expected documents:      {total_expected}")
    print(f"Retrieved correctly:     {total_found}")
    print(f"Document recall:         {recall:.3f}")
    print(f"Conversation hit rate:   {hit_rate:.3f}")

def evaluate(name, dataset, outputs):
    print("\n" + "=" * 55)
    print(f"EVALUATION: {name}")
    print("=" * 55)

    {row["id"]: row for row in outputs}

    lead_metrics(dataset, outputs)

    retrieval_metrics(dataset, outputs)

    calls = [row.get("provider_calls", 0) for row in outputs]
    tokens = [row.get("total_tokens", 0) for row in outputs]
    latencies = [row.get("latency_s", 0) for row in outputs]

    print("\nEFFICIENCY")
    print(f"Messages:             {len(outputs)}")
    print(f"Provider calls:       {sum(calls)}")
    print(f"Calls/message:        {statistics.mean(calls):.2f}" if calls else "Calls/message: N/A")
    print(f"Total tokens:         {sum(tokens)}")
    print(f"Tokens/message:       {statistics.mean(tokens):.1f}" if tokens else "Tokens/message: N/A")

    if latencies:
        ordered = sorted(latencies)
        p95_index = max(0, min(len(ordered) - 1, int(0.95 * len(ordered) + 0.999) - 1))
        print(f"Mean latency:         {statistics.mean(latencies):.4f}s")
        print(f"P95 latency:          {ordered[p95_index]:.4f}s")

    steps = {}
    for row in outputs:
        for step, usage in row.get("usage_by_step", {}).items():
            item = steps.setdefault(step, {"calls": 0, "tokens": 0})
            item["calls"] += usage.get("calls", 0)
            item["tokens"] += usage.get("tokens", 0)

    print("\nTOKEN USAGE BY STEP")
    if steps:
        for step, usage in steps.items():
            print(f"{step:22} calls={usage['calls']:4} tokens={usage['tokens']:7}")
    else:
        print("Per-step usage unavailable in output files.")

    # Mock replies cannot be used to measure answer quality.
    replies = [str(row.get("reply", "")) for row in outputs]
    mock_mode = any("[mock" in reply.lower() for reply in replies)

    print("\nANSWER QUALITY")
    if mock_mode:
        print("Groundedness:         N/A (mock replies)")
        print("Correct refusal rate: N/A (mock replies)")
        print("Language/script match:N/A (mock replies)")
    else:
        print("Groundedness:         Requires claim-level review or validated judge")
        print("Correct refusal rate: Requires refusal adjudication")
        print("Language/script match: Requires script evaluation")

    print("\nCOST")
    print("Cost:                 N/A (configure real provider pricing first)")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", default="conversations.jsonl")
    parser.add_argument("--baseline", default="results/baseline_outputs.jsonl")
    parser.add_argument("--optimized", default="results/optimized_outputs.jsonl")
    args = parser.parse_args()

    dataset = load_jsonl(args.dataset)
    baseline = load_jsonl(args.baseline)
    optimized = load_jsonl(args.optimized)

    evaluate("BASELINE", dataset, baseline)
    evaluate("OPTIMIZED", dataset, optimized)


if __name__ == "__main__":
    main()