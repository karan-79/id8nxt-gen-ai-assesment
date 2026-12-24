"""Replay five recorded reviews, or run them against a local model."""

import argparse
import json
from pathlib import Path
from typing import NamedTuple

from checker import check_answer, validate_review


RETURN = "Only unopened items can be returned within 30 days of delivery."
REFUND = "Refunds go to the original payment method."
POLICY = f"{RETURN} {REFUND} Gift cards are final sale."


class Case(NamedTuple):
    answer: str
    required: list[str]
    # Match a distinctive phrase so a trailing period doesn't affect the score.
    expected: list[tuple[str, str, str | None]]
    missing: list[str]


CASES = {
    "supported": Case(
        "Thanks for asking! We'll refund you through the same payment method you used.",
        [REFUND],
        [("same payment method", "supported", REFUND)],
        [],
    ),
    "unsupported": Case(
        "We'll email you a prepaid return label.",
        [],
        [("prepaid return label", "unsupported", None)],
        [],
    ),
    "mixed": Case(
        "Refunds go back to your original payment method, and return shipping is free.",
        [RETURN, REFUND],
        [("payment method", "supported", REFUND), ("shipping is free", "unsupported", None)],
        [RETURN],
    ),
    "contradiction": Case(
        "You can return opened items within 30 days of delivery.",
        [],
        [("opened items", "contradicted", RETURN)],
        [],
    ),
    "off topic": Case(
        "The capital of France is Paris.",
        [],
        [("Paris", "off_topic", None)],
        [],
    ),
}


def recordings() -> dict:
    path = Path(__file__).with_name("responses.json")
    return json.loads(path.read_text(encoding="utf-8"))


def matches(case: Case, result: dict) -> bool:
    claims = result["claims"]
    if result["missing_required"] != case.missing or len(claims) != len(case.expected):
        return False
    for item, (phrase, verdict, quote) in zip(claims, case.expected):
        if phrase not in item["claim"] or item["verdict"] != verdict or item["evidence"] != quote:
            return False
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Use the local Ollama model")
    args = parser.parse_args()
    saved = {} if args.live else recordings()
    print("Live model" if args.live else "Offline replay of recorded model responses")
    print(f"Policy: {POLICY}")
    failed = 0
    for name, case in CASES.items():
        print(f"\n{name.upper()}  |  {case.answer}")
        try:
            if args.live:
                result = check_answer(POLICY, case.answer, required=case.required)
            else:
                result = validate_review(saved[name], POLICY, case.answer, case.required)
        except ValueError as error:
            print(f"ERROR: {error}")
            failed += 1
            continue
        for item in result["claims"]:
            print(f"  [{item['verdict']}] {item['claim']}")
            if item["evidence"]:
                print(f"    Policy: {item['evidence']}")
        for fact in result["missing_required"]:
            print(f"  [missing] {fact}")
        if not matches(case, result):
            print(f"FAIL: expected {case.expected}, missing {case.missing}")
            failed += 1
    print(f"\n{len(CASES) - failed}/{len(CASES)} cases passed")
    raise SystemExit(1 if failed else 0)


if __name__ == "__main__":
    main()
