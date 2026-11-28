"""Create a two-turn eval, run it, wait for the verdict and print it.

**Running the eval places a real, billed phone call**, and saving it generates
speech that counts against the monthly character limit. The workspace needs
the `evals` feature; without it every call raises PermissionError with
code "FEATURE_NOT_ENABLED".

Before running:
    export NOPAQUE_API_KEY=your_key
    export TARGET_PHONE_NUMBER=+447700900000
    export VOICE_ID=...           # one of client.testing.list_voices()
"""
import os

from nopaque import Nopaque

with Nopaque() as client:
    saved = client.evals.create(
        name="Balance enquiry",
        phone_number=os.environ["TARGET_PHONE_NUMBER"],
        voice_id=os.environ["VOICE_ID"],
        # Turns and the final gate are sent as given, in the API's JSON shape.
        turns=[
            {
                "gate": {"expected": "Welcome to Example Bank, how can I help?"},
                "say": "I'd like to check my balance, please.",
                "assertions": {"maxResponseLatencyMs": 3000},
            },
            {
                "gate": {"expected": "Can I take your account number?", "threshold": 85},
                "say": "It's one two three four five six.",
            },
        ],
        final_gate={"expected": "Is there anything else I can help with?"},
    )
    if not saved.ready:
        # Some clips could not be generated; saving again retries only those.
        for failed in saved.failed_turns:
            print(f"turn {failed.index + 1}: {failed.code} {failed.message}")
        raise SystemExit(1)

    started = client.evals.run(saved.id)
    print(f"Started run {started.run.id}; waiting for the verdict...")

    run = client.evals.wait_for_run(
        saved.id,
        started.run.id,
        timeout=900.0,
        on_update=lambda r: print(f"  status={r.status} verdict={r.verdict.result}"),
    )
    print(f"Verdict: {run.verdict.result}")
    if run.verdict.failed_checks:
        first = run.verdict.failed_checks[0]
        print(f"First failed check: {first.kind} at turn {first.turn_index + 1}: {first.reason}")
