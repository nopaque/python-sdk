"""client.evals: /testing/evals and its runs (sync and async)."""
import json
from typing import Any, Dict, Optional

import httpx
import pytest
from pytest_httpx import HTTPXMock

from nopaque import (
    AsyncNopaque,
    ConflictError,
    Eval,
    EvalList,
    EvalRunDetail,
    EvalSaveResult,
    Nopaque,
    PermissionError,
    StartEvalRunResult,
)

BASE = "https://api.nopaque.co.uk"

TURNS = [
    {
        "gate": {"expected": "Welcome, how can I help?"},
        "say": "I'd like to check my balance.",
        "assertions": {"maxResponseLatencyMs": 3000},
    },
    {"id": "t-0002", "gate": {"expected": "Account number?", "threshold": 85}, "say": "123456"},
]
FINAL_GATE = {"expected": "Anything else?", "timeout": 20}


def _eval(**over: Any) -> Dict[str, Any]:
    body: Dict[str, Any] = {
        "id": "eval-1",
        "workspaceId": "ws-1",
        "name": "Balance",
        "phoneNumber": "+447700900000",
        "voiceId": "voice-1",
        "turns": [
            {
                "id": "t-0001",
                "gate": {"expected": "Welcome, how can I help?", "threshold": 90, "timeout": 30},
                "say": "I'd like to check my balance.",
                "assertions": {"maxResponseLatencyMs": 3000},
                "clip": {"audioId": "aud-1", "hash": "h1", "durationSecs": 2.4},
            }
        ],
        "finalGate": {"expected": "Anything else?", "threshold": 90, "timeout": 20},
        "ready": True,
        "version": 1,
        "createdAt": "2026-11-28T10:00:00.000Z",
        "updatedAt": "2026-11-28T10:00:00.000Z",
        "createdBy": "u-1",
        "updatedBy": "u-1",
    }
    body.update(over)
    return body


def _summary(result: str = "PENDING", run_id: str = "run-1") -> Dict[str, Any]:
    return {
        "id": run_id,
        "evalId": "eval-1",
        "evalName": "Balance",
        "evalVersion": 1,
        "runType": "eval",
        "status": "pending" if result == "PENDING" else "completed",
        "verdict": {
            "result": result,
            "failedChecks": [],
            "judge": None,
            "checkedAt": "2026-11-28T11:00:00.000Z",
        },
        "startedAt": "2026-11-28T11:00:00.000Z",
        "totalSteps": 2,
    }


def _detail(result: str) -> Dict[str, Any]:
    return {
        **_summary(result),
        "turns": [
            {
                "index": 0,
                "turnId": "t-0001",
                "say": "I'd like to check my balance.",
                "gate": {
                    "expected": "Welcome, how can I help?",
                    "threshold": 90,
                    "timeout": 30,
                    "outcome": "PASS" if result != "PENDING" else "not_reached",
                },
                "timing": None,
                "checks": {},
            }
        ],
        "finalGate": {
            "expected": "Anything else?",
            "threshold": 90,
            "timeout": 20,
            "outcome": "PASS" if result != "PENDING" else "not_reached",
        },
    }


def _json(request: httpx.Request) -> Optional[Dict[str, Any]]:
    if not request.content:
        return None
    body: Dict[str, Any] = json.loads(request.content)
    return body


def sync_client(max_retries: int = 0) -> Nopaque:
    return Nopaque(api_key="k", max_retries=max_retries)


# ---- authoring ---------------------------------------------------------------


def test_list(httpx_mock: HTTPXMock):
    httpx_mock.add_response(
        url=f"{BASE}/testing/evals",
        method="GET",
        json={
            "evals": [
                {
                    "id": "eval-1",
                    "name": "Balance",
                    "phoneNumber": "+447700900000",
                    "voiceId": "voice-1",
                    "turnCount": 2,
                    "ready": True,
                    "hasFinalGate": True,
                    "version": 3,
                    "createdAt": "2026-11-28T10:00:00.000Z",
                    "updatedAt": "2026-11-28T10:05:00.000Z",
                }
            ],
            "count": 1,
        },
    )
    c = sync_client()
    out = c.evals.list()
    assert isinstance(out, EvalList)
    assert out.count == 1
    assert out.evals[0].turn_count == 2
    assert out.evals[0].has_final_gate is True
    assert out.evals[0].phone_number == "+447700900000"
    c.close()


def test_create_sends_the_body_and_parses_failed_turns(httpx_mock: HTTPXMock):
    httpx_mock.add_response(
        url=f"{BASE}/testing/evals",
        method="POST",
        status_code=201,
        json=_eval(
            ready=False,
            failedTurns=[
                {"turnId": "t-0001", "index": 0, "code": "SYNTHESIS_FAILED", "message": "Turn 1"}
            ],
        ),
    )
    c = sync_client()
    out = c.evals.create(
        name="Balance",
        phone_number="+447700900000",
        voice_id="voice-1",
        turns=TURNS,
        final_gate=FINAL_GATE,
        carrier_route_id="route-1",
        voice_settings={"speed": 1.1},
        background_noise="cafe",
        rubric="Reads the balance back.",
    )
    req = httpx_mock.get_requests()[0]
    assert _json(req) == {
        "name": "Balance",
        "phoneNumber": "+447700900000",
        "voiceId": "voice-1",
        "turns": TURNS,
        "finalGate": FINAL_GATE,
        "carrierRouteId": "route-1",
        "voiceSettings": {"speed": 1.1},
        "backgroundNoise": "cafe",
        "rubric": "Reads the balance back.",
    }
    assert isinstance(out, EvalSaveResult)
    assert out.ready is False
    assert out.failed_turns[0].code == "SYNTHESIS_FAILED"
    assert out.failed_turns[0].turn_id == "t-0001"
    assert out.final_gate is not None and out.final_gate.timeout == 20
    c.close()


def test_create_leaves_out_optional_fields_not_given(httpx_mock: HTTPXMock):
    httpx_mock.add_response(
        url=f"{BASE}/testing/evals", method="POST", status_code=201, json=_eval(failedTurns=[])
    )
    c = sync_client()
    c.evals.create(name="Balance", phone_number="+447700900000", voice_id="voice-1", turns=TURNS)
    assert _json(httpx_mock.get_requests()[0]) == {
        "name": "Balance",
        "phoneNumber": "+447700900000",
        "voiceId": "voice-1",
        "turns": TURNS,
    }
    c.close()


def test_get(httpx_mock: HTTPXMock):
    httpx_mock.add_response(url=f"{BASE}/testing/evals/eval-1", method="GET", json=_eval())
    c = sync_client()
    out = c.evals.get("eval-1")
    assert isinstance(out, Eval)
    assert out.turns[0].clip is not None and out.turns[0].clip.audio_id == "aud-1"
    assert out.turns[0].assertions is not None
    assert out.turns[0].assertions.max_response_latency_ms == 3000
    c.close()


def test_path_segments_are_encoded(httpx_mock: HTTPXMock):
    httpx_mock.add_response(url=f"{BASE}/testing/evals/a%2Fb/runs/r%3F1", json=_detail("PASS"))
    c = sync_client()
    c.evals.get_run("a/b", "r?1")
    c.close()


def test_update_puts_the_whole_eval_with_version(httpx_mock: HTTPXMock):
    httpx_mock.add_response(
        url=f"{BASE}/testing/evals/eval-1",
        method="PUT",
        json=_eval(version=4, failedTurns=[]),
    )
    c = sync_client()
    out = c.evals.update(
        "eval-1",
        version=3,
        name="Balance",
        phone_number="+447700900000",
        voice_id="voice-1",
        turns=TURNS,
        final_gate=FINAL_GATE,
    )
    assert _json(httpx_mock.get_requests()[0]) == {
        "version": 3,
        "name": "Balance",
        "phoneNumber": "+447700900000",
        "voiceId": "voice-1",
        "turns": TURNS,
        "finalGate": FINAL_GATE,
    }
    assert out.version == 4
    assert out.failed_turns == []
    c.close()


def test_update_version_conflict_is_a_conflict_error(httpx_mock: HTTPXMock):
    httpx_mock.add_response(
        url=f"{BASE}/testing/evals/eval-1",
        method="PUT",
        status_code=409,
        json={"error": "This eval has changed", "code": "VERSION_CONFLICT", "current": _eval()},
    )
    c = sync_client()
    with pytest.raises(ConflictError) as ei:
        c.evals.update(
            "eval-1", version=1, name="n", phone_number="+447700900000", voice_id="v", turns=TURNS
        )
    assert ei.value.code == "VERSION_CONFLICT"
    c.close()


def test_delete(httpx_mock: HTTPXMock):
    httpx_mock.add_response(
        url=f"{BASE}/testing/evals/eval-1",
        method="DELETE",
        json={"id": "eval-1", "deleted": True, "clipsDeleted": 2},
    )
    c = sync_client()
    out = c.evals.delete("eval-1")
    assert out.id == "eval-1"
    assert out.deleted is True
    assert out.clips_deleted == 2
    c.close()


# ---- runs --------------------------------------------------------------------


def test_run_posts_with_no_body(httpx_mock: HTTPXMock):
    httpx_mock.add_response(
        url=f"{BASE}/testing/evals/eval-1/runs",
        method="POST",
        status_code=202,
        json={"message": "Eval run started", "run": _summary()},
    )
    c = sync_client()
    out = c.evals.run("eval-1")
    req = httpx_mock.get_requests()[0]
    assert req.content == b""
    assert isinstance(out, StartEvalRunResult)
    assert out.message == "Eval run started"
    assert out.run.verdict.result == "PENDING"
    assert out.run.run_type == "eval"
    c.close()


def test_run_not_ready_is_a_conflict_error(httpx_mock: HTTPXMock):
    httpx_mock.add_response(
        url=f"{BASE}/testing/evals/eval-1/runs",
        method="POST",
        status_code=409,
        json={
            "error": "This eval has turns without a clip.",
            "code": "EVAL_NOT_READY",
            "failedTurns": [
                {"turnId": "t-1", "index": 0, "code": "GENERATION_DEFERRED", "message": "m"}
            ],
        },
    )
    c = sync_client()
    with pytest.raises(ConflictError) as ei:
        c.evals.run("eval-1")
    assert ei.value.code == "EVAL_NOT_READY"
    c.close()


def test_feature_not_enabled_is_a_permission_error(httpx_mock: HTTPXMock):
    httpx_mock.add_response(
        url=f"{BASE}/testing/evals",
        method="GET",
        status_code=403,
        json={
            "error": "Evals are not enabled for this workspace",
            "code": "FEATURE_NOT_ENABLED",
            "feature": "evals",
        },
    )
    c = sync_client()
    with pytest.raises(PermissionError) as ei:
        c.evals.list()
    assert ei.value.code == "FEATURE_NOT_ENABLED"
    c.close()


def test_list_runs_follows_next_cursor(httpx_mock: HTTPXMock):
    httpx_mock.add_response(
        url=f"{BASE}/testing/evals/eval-1/runs",
        method="GET",
        json={"runs": [_summary("PASS", "run-1"), _summary("FAIL", "run-2")], "nextCursor": "c1"},
    )
    httpx_mock.add_response(
        url=f"{BASE}/testing/evals/eval-1/runs?cursor=c1",
        method="GET",
        json={"runs": [_summary("ERROR", "run-3")]},
    )
    c = sync_client()
    ids = [r.id for r in c.evals.list_runs("eval-1")]
    assert ids == ["run-1", "run-2", "run-3"]
    reqs = httpx_mock.get_requests()
    assert len(reqs) == 2
    assert "nextToken" not in str(reqs[1].url)
    c.close()


def test_list_runs_page_sends_limit_and_cursor(httpx_mock: HTTPXMock):
    httpx_mock.add_response(
        url=f"{BASE}/testing/evals/eval-1/runs?limit=5&cursor=c0",
        method="GET",
        json={"runs": [_summary("PASS")], "nextCursor": "c1"},
    )
    c = sync_client()
    page = c.evals.list_runs_page("eval-1", limit=5, cursor="c0")
    assert [r.verdict.result for r in page.items] == ["PASS"]
    assert page.next_token == "c1"
    c.close()


def test_list_runs_page_without_next_cursor(httpx_mock: HTTPXMock):
    httpx_mock.add_response(
        url=f"{BASE}/testing/evals/eval-1/runs", method="GET", json={"runs": []}
    )
    c = sync_client()
    page = c.evals.list_runs_page("eval-1")
    assert page.items == []
    assert page.next_token is None
    c.close()


def test_get_run(httpx_mock: HTTPXMock):
    httpx_mock.add_response(
        url=f"{BASE}/testing/evals/eval-1/runs/run-1", method="GET", json=_detail("PASS")
    )
    c = sync_client()
    out = c.evals.get_run("eval-1", "run-1")
    assert isinstance(out, EvalRunDetail)
    assert out.turns[0].gate.outcome == "PASS"
    assert out.final_gate.outcome == "PASS"
    c.close()


def test_wait_for_run_polls_while_pending_and_stops_on_pass(httpx_mock: HTTPXMock):
    url = f"{BASE}/testing/evals/eval-1/runs/run-1"
    httpx_mock.add_response(url=url, json=_detail("PENDING"))
    httpx_mock.add_response(url=url, json=_detail("PENDING"))
    httpx_mock.add_response(url=url, json=_detail("PASS"))
    seen = []
    c = sync_client()
    out = c.evals.wait_for_run(
        "eval-1", "run-1", poll_interval=0, on_update=lambda r: seen.append(r.verdict.result)
    )
    assert out.verdict.result == "PASS"
    assert seen == ["PENDING", "PENDING", "PASS"]
    assert len(httpx_mock.get_requests()) == 3
    c.close()


def test_wait_for_run_settles_on_a_completed_status_only_when_judged(httpx_mock: HTTPXMock):
    # The call has completed but the judge has not answered: still PENDING.
    url = f"{BASE}/testing/evals/eval-1/runs/run-1"
    pending = _detail("PENDING")
    pending["status"] = "completed"
    httpx_mock.add_response(url=url, json=pending)
    httpx_mock.add_response(url=url, json=_detail("NOT_JUDGED"))
    c = sync_client()
    out = c.evals.wait_for_run("eval-1", "run-1", poll_interval=0)
    assert out.verdict.result == "NOT_JUDGED"
    assert len(httpx_mock.get_requests()) == 2
    c.close()


# ---- billed calls are never retried -------------------------------------------


def _call_billed(c: Nopaque, which: str) -> None:
    if which == "create":
        c.evals.create(name="n", phone_number="+447700900000", voice_id="v", turns=TURNS)
    elif which == "update":
        c.evals.update(
            "eval-1", version=1, name="n", phone_number="+447700900000", voice_id="v", turns=TURNS
        )
    else:
        c.evals.run("eval-1")


_BILLED = [
    ("create", "POST", f"{BASE}/testing/evals"),
    ("update", "PUT", f"{BASE}/testing/evals/eval-1"),
    ("run", "POST", f"{BASE}/testing/evals/eval-1/runs"),
]


@pytest.mark.parametrize(("which", "method", "url"), _BILLED)
def test_billed_call_is_not_retried_after_a_dropped_connection(
    httpx_mock: HTTPXMock, which: str, method: str, url: str
):
    from nopaque import APIConnectionError

    httpx_mock.add_exception(httpx.ReadError("connection reset"), method=method, url=url)
    c = sync_client(max_retries=3)
    with pytest.raises(APIConnectionError):
        _call_billed(c, which)
    assert len(httpx_mock.get_requests()) == 1
    c.close()


@pytest.mark.parametrize(("which", "method", "url"), _BILLED)
def test_billed_call_is_not_retried_on_429(
    httpx_mock: HTTPXMock, which: str, method: str, url: str
):
    from nopaque import RateLimitError

    httpx_mock.add_response(
        method=method, url=url, status_code=429, headers={"retry-after": "0"}, json={"error": "r"}
    )
    c = sync_client(max_retries=3)
    with pytest.raises(RateLimitError):
        _call_billed(c, which)
    assert len(httpx_mock.get_requests()) == 1
    c.close()


def test_billed_call_retries_when_the_caller_opts_in(httpx_mock: HTTPXMock):
    url = f"{BASE}/testing/evals/eval-1/runs"
    httpx_mock.add_response(
        method="POST", url=url, status_code=429, headers={"retry-after": "0"}, json={"error": "r"}
    )
    httpx_mock.add_response(
        method="POST",
        url=url,
        status_code=202,
        json={"message": "Eval run started", "run": _summary()},
    )
    c = sync_client(max_retries=0)
    out = c.evals.run("eval-1", request_options={"max_retries": 1})
    assert out.run.id == "run-1"
    assert len(httpx_mock.get_requests()) == 2
    c.close()


# ---- async -------------------------------------------------------------------


def async_client(max_retries: int = 0) -> AsyncNopaque:
    return AsyncNopaque(api_key="k", max_retries=max_retries)


async def test_async_list_and_get(httpx_mock: HTTPXMock):
    httpx_mock.add_response(
        url=f"{BASE}/testing/evals", method="GET", json={"evals": [], "count": 0}
    )
    httpx_mock.add_response(url=f"{BASE}/testing/evals/eval-1", method="GET", json=_eval())
    c = async_client()
    lst = await c.evals.list()
    assert lst.count == 0 and lst.evals == []
    got = await c.evals.get("eval-1")
    assert got.id == "eval-1"
    await c.aclose()


async def test_async_create_update_delete(httpx_mock: HTTPXMock):
    httpx_mock.add_response(
        url=f"{BASE}/testing/evals", method="POST", status_code=201, json=_eval(failedTurns=[])
    )
    httpx_mock.add_response(
        url=f"{BASE}/testing/evals/eval-1", method="PUT", json=_eval(version=2, failedTurns=[])
    )
    httpx_mock.add_response(
        url=f"{BASE}/testing/evals/eval-1",
        method="DELETE",
        json={"id": "eval-1", "deleted": True, "clipsDeleted": 1},
    )
    c = async_client()
    created = await c.evals.create(
        name="Balance",
        phone_number="+447700900000",
        voice_id="voice-1",
        turns=TURNS,
        final_gate=FINAL_GATE,
    )
    assert created.version == 1
    updated = await c.evals.update(
        "eval-1",
        version=1,
        name="Balance",
        phone_number="+447700900000",
        voice_id="voice-1",
        turns=TURNS,
        rubric="r",
    )
    assert updated.version == 2
    reqs = httpx_mock.get_requests()
    assert _json(reqs[0]) == {
        "name": "Balance",
        "phoneNumber": "+447700900000",
        "voiceId": "voice-1",
        "turns": TURNS,
        "finalGate": FINAL_GATE,
    }
    assert _json(reqs[1]) == {
        "version": 1,
        "name": "Balance",
        "phoneNumber": "+447700900000",
        "voiceId": "voice-1",
        "turns": TURNS,
        "rubric": "r",
    }
    deleted = await c.evals.delete("eval-1")
    assert deleted.clips_deleted == 1
    await c.aclose()


async def test_async_run_list_runs_and_wait(httpx_mock: HTTPXMock):
    httpx_mock.add_response(
        url=f"{BASE}/testing/evals/eval-1/runs",
        method="POST",
        status_code=202,
        json={"message": "Eval run started", "run": _summary()},
    )
    httpx_mock.add_response(
        url=f"{BASE}/testing/evals/eval-1/runs",
        method="GET",
        json={"runs": [_summary("PASS", "run-1")], "nextCursor": "c1"},
    )
    httpx_mock.add_response(
        url=f"{BASE}/testing/evals/eval-1/runs?cursor=c1",
        method="GET",
        json={"runs": [_summary("FAIL", "run-2")]},
    )
    url = f"{BASE}/testing/evals/eval-1/runs/run-1"
    httpx_mock.add_response(url=url, json=_detail("PENDING"))
    httpx_mock.add_response(url=url, json=_detail("FAIL"))
    c = async_client()
    started = await c.evals.run("eval-1")
    assert httpx_mock.get_requests()[0].content == b""
    assert started.run.id == "run-1"
    ids = [r.id async for r in c.evals.list_runs("eval-1")]
    assert ids == ["run-1", "run-2"]
    done = await c.evals.wait_for_run("eval-1", "run-1", poll_interval=0)
    assert done.verdict.result == "FAIL"
    await c.aclose()


async def test_async_list_runs_page(httpx_mock: HTTPXMock):
    httpx_mock.add_response(
        url=f"{BASE}/testing/evals/eval-1/runs?limit=2",
        method="GET",
        json={"runs": [_summary("PASS")], "nextCursor": "c9"},
    )
    c = async_client()
    page = await c.evals.list_runs_page("eval-1", limit=2)
    assert page.next_token == "c9"
    await c.aclose()


async def test_async_feature_not_enabled_is_a_permission_error(httpx_mock: HTTPXMock):
    httpx_mock.add_response(
        url=f"{BASE}/testing/evals/eval-1/runs/run-1",
        method="GET",
        status_code=403,
        json={"error": "off", "code": "FEATURE_NOT_ENABLED", "feature": "evals"},
    )
    c = async_client()
    with pytest.raises(PermissionError) as ei:
        await c.evals.get_run("eval-1", "run-1")
    assert ei.value.code == "FEATURE_NOT_ENABLED"
    await c.aclose()


async def test_async_run_not_ready_is_a_conflict_error(httpx_mock: HTTPXMock):
    httpx_mock.add_response(
        url=f"{BASE}/testing/evals/eval-1/runs",
        method="POST",
        status_code=409,
        json={"error": "no final gate", "code": "EVAL_NOT_READY", "failedTurns": []},
    )
    c = async_client()
    with pytest.raises(ConflictError) as ei:
        await c.evals.run("eval-1")
    assert ei.value.code == "EVAL_NOT_READY"
    await c.aclose()


@pytest.mark.parametrize(("which", "method", "url"), _BILLED)
async def test_async_billed_call_is_not_retried_after_a_dropped_connection(
    httpx_mock: HTTPXMock, which: str, method: str, url: str
):
    from nopaque import APIConnectionError

    httpx_mock.add_exception(httpx.ReadError("connection reset"), method=method, url=url)
    c = async_client(max_retries=3)
    with pytest.raises(APIConnectionError):
        if which == "create":
            await c.evals.create(
                name="n", phone_number="+447700900000", voice_id="v", turns=TURNS
            )
        elif which == "update":
            await c.evals.update(
                "eval-1",
                version=1,
                name="n",
                phone_number="+447700900000",
                voice_id="v",
                turns=TURNS,
            )
        else:
            await c.evals.run("eval-1")
    assert len(httpx_mock.get_requests()) == 1
    await c.aclose()
