"""Check an answer against the wording of a plain-text policy."""

import argparse
import json
import re
from dataclasses import asdict, dataclass


SENTENCE_BOUNDARY = re.compile(r"(?<=[.!?])\s+")
CLAIM_BOUNDARY = re.compile(r",\s+(?:and|but)\s+", re.IGNORECASE)


@dataclass(frozen=True)
class ClaimResult:
    claim: str
    verdict: str
    evidence: str | None


def normalize(text: str) -> str:
    """Ignore case, runs of whitespace, and an optional final period."""
    return " ".join(text.casefold().split()).removesuffix(".")


def check_answer(reference: str, answer: str) -> list[ClaimResult]:
    """Match each answer claim to a whole sentence in the reference."""
    evidence_by_text = {}
    for sentence in SENTENCE_BOUNDARY.split(reference.strip()):
        if sentence:
            evidence_by_text.setdefault(normalize(sentence), sentence)

    results = []
    for sentence in SENTENCE_BOUNDARY.split(answer.strip()):
        for claim in CLAIM_BOUNDARY.split(sentence):
            if claim:
                evidence = evidence_by_text.get(normalize(claim))
                verdict = "supported" if evidence is not None else "unsupported"
                results.append(ClaimResult(claim, verdict, evidence))
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", help="The policy text")
    parser.add_argument("answer", help="The answer to check")
    args = parser.parse_args()
    results = check_answer(args.reference, args.answer)
    print(json.dumps([asdict(result) for result in results], indent=2))


if __name__ == "__main__":
    main()
