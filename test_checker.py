import io
import json
import unittest
from unittest.mock import patch

import baseline
from checker import check_answer
from examples import CASES, POLICY, REFUND, RETURN, matches, recordings


class JudgeTests(unittest.TestCase):
    @patch("checker.call_ollama")
    def test_five_recorded_cases(self, call):
        saved = recordings()
        for name, case in CASES.items():
            with self.subTest(case=name):
                call.return_value = saved[name]
                result = check_answer(POLICY, case.answer, required=case.required)
                self.assertTrue(matches(case, result), result)

    @patch("llm.urlopen")
    def test_mixed_answer_and_missing_requirement(self, send):
        case = CASES["mixed"]
        # Stand in for the HTTP response. The checker still builds the prompt,
        # parses the JSON, checks quotes, and computes the missing fact.
        reply = {
            "claims": [
                {
                    "claim": "Refunds go back to your original payment method",
                    "verdict": "supported",
                    "evidence": REFUND,
                },
                {
                    "claim": "return shipping is free.",
                    "verdict": "unsupported",
                    "evidence": "",
                },
            ],
            # The judge mistakenly marks both as covered. Only one has evidence.
            "covered_required": [REFUND, RETURN],
        }
        envelope = {"message": {"content": json.dumps(reply)}}
        send.return_value = io.BytesIO(json.dumps(envelope).encode())

        result = check_answer(POLICY, case.answer, required=case.required)

        send.assert_called_once()
        payload = json.loads(send.call_args.args[0].data)
        self.assertEqual(
            json.loads(payload["messages"][1]["content"].splitlines()[0]),
            {"reference": POLICY, "answer": case.answer, "required": [RETURN, REFUND]},
        )
        self.assertEqual(result["missing_required"], [RETURN])
        self.assertEqual(result["claims"][0]["evidence"], REFUND)
        self.assertIsNone(result["claims"][1]["evidence"])

    @patch("checker.call_ollama")
    def test_conflict_shows_the_correction_and_unrelated_text_gets_no_quote(self, call):
        wrong = "You can return opened items within 30 days of delivery."
        unrelated = "The capital of France is Paris."
        call.return_value = {
            "claims": [
                {"claim": wrong, "verdict": "contradicted", "evidence": RETURN},
                {"claim": unrelated, "verdict": "off_topic", "evidence": ""},
            ],
            "covered_required": [],
        }
        result = check_answer(POLICY, f"{wrong} {unrelated}", required=[RETURN])
        self.assertEqual(result["claims"][0]["evidence"], RETURN)
        self.assertIsNone(result["claims"][1]["evidence"])
        self.assertEqual(result["missing_required"], [RETURN])

    @patch("checker.call_ollama")
    def test_rejects_bad_judge_outputs(self, call):
        answer = "Gift cards can be returned."
        for claim, verdict, evidence, message in [
            (answer, "supported", "We accept gift card returns.", "Invalid policy quote"),
            (answer, "contradicted", "", "Invalid policy quote"),
            ("Free shipping.", "unsupported", "", "Claim missing"),
            (answer, "probably", "", "Unknown verdict"),
        ]:
            with self.subTest(message=message, verdict=verdict):
                call.return_value = {
                    "claims": [{"claim": claim, "verdict": verdict, "evidence": evidence}],
                    "covered_required": [],
                }
                with self.assertRaisesRegex(ValueError, message):
                    check_answer(POLICY, answer)

    @patch("checker.call_ollama")
    def test_empty_answer_and_invalid_checklist_need_no_model(self, call):
        self.assertEqual(
            check_answer(POLICY, "", required=[REFUND]),
            {"claims": [], "missing_required": [REFUND]},
        )
        with self.assertRaisesRegex(ValueError, "exact policy quotes"):
            check_answer(POLICY, "Hello!", required=["Shipping is free."])
        call.assert_not_called()


class BaselineTests(unittest.TestCase):
    def test_simple_answers(self):
        rule = "Customers can return unopened items within 30 days."
        for answer, expected in [
            (rule.upper(), ["supported"]),
            ("Shipping is free.", ["unsupported"]),
            (rule.removesuffix(".") + ", and shipping is free.", ["supported", "unsupported"]),
            (rule.replace("30", "60"), ["unsupported"]),
            (rule.replace("unopened ", ""), ["unsupported"]),
        ]:
            with self.subTest(answer=answer):
                results = baseline.check_answer(rule, answer)
                self.assertEqual([item.verdict for item in results], expected)
                for item in results:
                    self.assertEqual(item.evidence, rule if item.verdict == "supported" else None)
