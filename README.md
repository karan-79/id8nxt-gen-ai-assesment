# AI Answer Grounding Checker

**[Live demo](https://grounded-claim-review-79.velvetyskylark8.chatgpt.site/)** · Explore five recorded replies, select a finding to inspect the policy evidence, or view the JSON output.

A Python CLI that checks a customer support reply against a policy, one claim at a time. It quotes the policy when a claim is supported or contradicted and flags any required facts the reply leaves out.

## Quick start

For offline viewing, open [demo.html](demo.html) in a browser after cloning the repo.

Run the five examples with Python 3.10 or newer. The demo uses only the standard library.

```sh
python3 examples.py
```

This replays [recorded Qwen responses](responses.json) through the checker and compares the results with [expected verdicts](examples.py). It runs offline and exits with a nonzero status on a mismatch.

## Mixed answer

**Policy**

> Only unopened items can be returned within 30 days of delivery. Refunds go to the original payment method. Gift cards are final sale.

**Reply**

> Refunds go back to your original payment method, and return shipping is free.

For this example, the reply must cover the return window and refund method. The policy says nothing about shipping costs.

```json
{
  "claims": [
    {
      "claim": "Refunds go back to your original payment method",
      "verdict": "supported",
      "evidence": "Refunds go to the original payment method."
    },
    {
      "claim": "return shipping is free",
      "verdict": "unsupported",
      "evidence": null
    }
  ],
  "missing_required": [
    "Only unopened items can be returned within 30 days of delivery."
  ]
}
```

A claim is `contradicted` when the policy explicitly rules it out, such as allowing returns of opened items. An unrelated assertion gets `off_topic`.

## Check a new reply

With [Ollama](https://ollama.com/download) running locally, pull the model once and run the checker.

```sh
ollama pull qwen3:4b-instruct
python3 checker.py \
  'Only unopened items can be returned within 30 days of delivery. Refunds go to the original payment method. Gift cards are final sale.' \
  'Refunds go back to your original payment method, and return shipping is free.' \
  --required 'Only unopened items can be returned within 30 days of delivery.' \
  --required 'Refunds go to the original payment method.'
```

Each optional `--required` flag takes an exact policy quote. Omit the flags to check only what the reply says.

For a quick offline check of new text, the exact-match baseline accepts the same two positional arguments. It misses paraphrases.

```sh
python3 baseline.py 'Refunds take five days.' 'Refunds take five days, and shipping is free.'
```

## Verification

```sh
python3 -m unittest -v
```

The tests mock the model call to check the five cases, malformed verdicts, invented quotes, and incorrect claims of coverage. Run `python3 examples.py --live` to evaluate fresh model responses against the same expectations.

## Design and limitations

```mermaid
flowchart LR
    A[Policy and reply] --> B[Local model]
    B --> C[Verify quotes and coverage]
    D[Recorded responses] --> C
    C --> E[JSON verdicts]
```

I used a local model to recognize paraphrases and split compound replies. Python checks that each claim appears in the reply and each citation appears in the policy. A required fact counts as covered only when the model marks it covered and a supported claim cites it.

In an early run, the model accepted the entire mixed reply based on the refund rule alone. I added a compound example to the prompt. The model can still overlook a claim or attach a genuine quote to the wrong promise.

I would next test pairs of replies that differ by a single detail, such as a 30-day versus a 60-day deadline, and measure how often the judge accepts the incorrect version.
