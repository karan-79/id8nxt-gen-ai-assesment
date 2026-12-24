"""Check the factual claims in a support reply against a reference policy."""

import argparse
import json

from llm import DEFAULT_MODEL, call_ollama


VERDICTS = ("supported", "unsupported", "contradicted", "off_topic")


def is_quote(text: str, source: str) -> bool:
    return isinstance(text, str) and bool(text.strip()) and text in source


def validate_claim(item: dict, reference: str, answer: str) -> dict:
    if not isinstance(item, dict):
        raise ValueError("Invalid claim object")
    claim = item.get("claim")
    verdict = item.get("verdict")
    evidence = item.get("evidence")
    if not is_quote(claim, answer):
        raise ValueError(f"Claim missing from answer: {claim!r}")
    if verdict not in VERDICTS:
        raise ValueError(f"Unknown verdict: {verdict!r}")
    if verdict in ("supported", "contradicted"):
        if not is_quote(evidence, reference):
            raise ValueError(f"Invalid policy quote: {evidence!r}")
    elif evidence != "":
        raise ValueError(f"Unexpected evidence for {verdict}")
    return {"claim": claim, "verdict": verdict, "evidence": evidence or None}


def check_answer(reference: str, answer: str, *, required=(), model=DEFAULT_MODEL) -> dict:
    """Validate the model's citations and compute any missing checklist entries."""
    if not reference.strip():
        raise ValueError("Provide a nonempty reference")
    if isinstance(required, str):
        raise ValueError("Provide required facts as a list of exact policy quotes")
    required = list(required)
    if not all(is_quote(fact, reference) for fact in required):
        raise ValueError("Provide required facts as a list of exact policy quotes")
    if not answer.strip():
        return {"claims": [], "missing_required": required}

    review = call_ollama(
        {"reference": reference, "answer": answer, "required": required}, model
    )
    return validate_review(review, reference, answer, required)


def validate_review(review: dict, reference: str, answer: str, required=()) -> dict:
    """Verify source quotes and compute omissions for live or recorded judgments."""
    if not isinstance(review, dict) or not isinstance(review.get("claims"), list):
        raise ValueError("Expected a list of claims")

    claims = [validate_claim(item, reference, answer) for item in review["claims"]]
    covered = review.get("covered_required")
    if not isinstance(covered, list) or any(fact not in required for fact in covered):
        raise ValueError("Invalid coverage of required facts")
    # A judge may copy the entire checklist into covered_required. Count a
    # fact only when a supported claim also cites that part of the policy.
    citations = [item["evidence"] for item in claims if item["verdict"] == "supported"]
    missing = [
        fact for fact in required
        if fact not in covered or not any(fact in quote for quote in citations)
    ]
    return {"claims": claims, "missing_required": missing}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", help="Full policy text")
    parser.add_argument("answer", help="Full support reply")
    parser.add_argument(
        "--required", action="append", default=[], help="Required policy quote (repeatable)"
    )
    parser.add_argument("--model", default=DEFAULT_MODEL)
    args = parser.parse_args()
    try:
        result = check_answer(
            args.reference, args.answer, required=args.required, model=args.model
        )
    except ValueError as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
