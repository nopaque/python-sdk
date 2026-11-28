"""Live eval test against the dev API: create, get, run, wait, delete.

**This places a real, billed phone call** to NOPAQUE_EVAL_PHONE_NUMBER and
generates speech, so it is skipped unless both NOPAQUE_API_KEY and
NOPAQUE_EVAL_PHONE_NUMBER are set; the nightly smoke run sets only the key.
The workspace needs the ``evals`` feature and the key ``testing:write``.

    NOPAQUE_BASE_URL=https://api.dev.nopaque.co.uk \
    NOPAQUE_API_KEY=... \
    NOPAQUE_EVAL_PHONE_NUMBER=+44... \
    NOPAQUE_EVAL_VOICE_ID=... \
    NOPAQUE_EVAL_GATE="what the line says first" \
    NOPAQUE_EVAL_FINAL_GATE="what the line says after the caller's turn" \
    hatch run integration -k evals
"""
import os

import pytest

from nopaque import Nopaque

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not (os.environ.get("NOPAQUE_API_KEY") and os.environ.get("NOPAQUE_EVAL_PHONE_NUMBER")),
        reason="NOPAQUE_API_KEY and NOPAQUE_EVAL_PHONE_NUMBER not both set",
    ),
]

REQUIRED = ("NOPAQUE_EVAL_VOICE_ID", "NOPAQUE_EVAL_GATE", "NOPAQUE_EVAL_FINAL_GATE")


def test_create_run_and_wait_for_an_eval():
    missing = [name for name in REQUIRED if not os.environ.get(name)]
    if missing:
        pytest.fail(f"set {', '.join(missing)} to run the eval integration test")

    with Nopaque() as client:
        created = client.evals.create(
            name="sdk-integration-eval (python)",
            phone_number=os.environ["NOPAQUE_EVAL_PHONE_NUMBER"],
            voice_id=os.environ["NOPAQUE_EVAL_VOICE_ID"],
            turns=[
                {
                    "gate": {"expected": os.environ["NOPAQUE_EVAL_GATE"]},
                    "say": "Hello, I am calling to check my account balance.",
                }
            ],
            final_gate={"expected": os.environ["NOPAQUE_EVAL_FINAL_GATE"]},
        )
        try:
            assert created.failed_turns == [], created.failed_turns
            assert created.ready is True

            got = client.evals.get(created.id)
            assert got.id == created.id
            assert got.version == created.version

            started = client.evals.run(created.id)
            assert started.run.eval_id == created.id

            done = client.evals.wait_for_run(
                created.id,
                started.run.id,
                timeout=600.0,
                on_update=lambda r: print(f"  status={r.status} verdict={r.verdict.result}"),
            )
            assert done.verdict.result not in ("PENDING", "ERROR"), done.verdict
        finally:
            client.evals.delete(created.id)
