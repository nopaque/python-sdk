"""Models for /testing/evals endpoints and their runs.

An eval is a scripted voice test: a list of caller turns, each spoken from a
clip generated when the eval is saved, played after the agent says the
turn's expected phrase (its gate). Field names follow the API's JSON (the
api's ``packages/functions/evals/types.ts`` and ``runTypes.ts``); each
snake_case attribute reads and writes the camelCase key, so
``max_response_latency_ms`` is ``maxResponseLatencyMs`` on the wire.
"""
from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict


def _camel(name: str) -> str:
    head, *rest = name.split("_")
    return head + "".join(word.capitalize() for word in rest)


#: Why a turn has no clip after a save.
EvalClipErrorCode = Literal[
    "TTS_MONTHLY_LIMIT_REACHED",
    "SYNTHESIS_FAILED",
    "GENERATION_DEFERRED",
    "CLIP_LENGTH_UNKNOWN",
    "SPEECH_UNAVAILABLE",
]
EvalBackgroundNoise = Literal["cafe", "street", "home", "wind"]
#: ``PENDING`` until the run is settled; :meth:`EvalsResource.wait_for_run`
#: polls until it is anything else.
EvalVerdictResult = Literal["PASS", "FAIL", "ERROR", "PENDING", "NOT_JUDGED"]
EvalCheckKind = Literal["gate", "reply_latency", "dead_air"]
EvalCheckReason = Literal["not_heard", "timed_out", "error", "over_limit", "not_measured"]
EvalJudgeState = Literal["PENDING", "PASSED", "FAILED", "NOT_JUDGED", "SKIPPED"]
EvalNotJudgedReason = Literal["unreachable", "gateway_error", "invalid_response"]
EvalSkippedReason = Literal["gate_missed", "call_incomplete"]
EvalGateOutcome = Literal["PASS", "FAIL", "TIMEOUT", "ERROR", "not_reached"]


class _EvalsBase(BaseModel):
    model_config = ConfigDict(
        extra="allow",
        populate_by_name=True,
        alias_generator=_camel,
    )


# ---- the eval -----------------------------------------------------------------


class EvalGate(_EvalsBase):
    """What the agent must say before a turn is played (or, as ``final_gate``,
    after the last one). ``threshold`` is a percentage (server default 90);
    ``timeout`` is whole seconds (server default 30)."""

    expected: str
    threshold: float
    timeout: int


class EvalTurnAssertions(_EvalsBase):
    max_response_latency_ms: Optional[int] = None
    max_dead_air_secs: Optional[float] = None


class EvalClip(_EvalsBase):
    audio_id: str
    hash: str
    duration_secs: float


class EvalClipError(_EvalsBase):
    code: EvalClipErrorCode
    message: str


class EvalTurn(_EvalsBase):
    id: str
    gate: EvalGate
    say: str
    assertions: Optional[EvalTurnAssertions] = None
    #: None when the clip could not be generated; ``clip_error`` says why.
    clip: Optional[EvalClip] = None
    clip_error: Optional[EvalClipError] = None


class Eval(_EvalsBase):
    id: str
    workspace_id: str
    name: str
    phone_number: str
    carrier_route_id: Optional[str] = None
    voice_id: str
    #: ``speed``, ``volume``, ``emotion``; Ultra voices only.
    voice_settings: Optional[Dict[str, Any]] = None
    background_noise: Optional[EvalBackgroundNoise] = None
    rubric: Optional[str] = None
    turns: List[EvalTurn]
    #: Without a final gate the eval saves but cannot be run.
    final_gate: Optional[EvalGate] = None
    #: True only when every turn has a clip.
    ready: bool
    #: 1 on create, +1 on each update. Send it back to ``update``.
    version: int
    created_at: str
    updated_at: str
    created_by: str
    updated_by: str


class FailedTurn(_EvalsBase):
    """A turn whose clip is missing after a save. ``index`` is 0-based."""

    turn_id: str
    index: int
    code: EvalClipErrorCode
    message: str


class EvalSaveResult(Eval):
    """The eval as stored by ``create`` or ``update``, with the turns whose
    clip is still missing. Saving again retries only those."""

    failed_turns: List[FailedTurn]


class EvalSummary(_EvalsBase):
    id: str
    name: str
    phone_number: str
    carrier_route_id: Optional[str] = None
    voice_id: str
    background_noise: Optional[EvalBackgroundNoise] = None
    turn_count: int
    ready: bool
    has_final_gate: bool
    version: int
    created_at: str
    updated_at: str


class EvalList(_EvalsBase):
    """Every eval in the workspace, newest ``updated_at`` first. Not paginated."""

    evals: List[EvalSummary]
    count: int


class DeleteEvalResult(_EvalsBase):
    id: str
    deleted: bool
    clips_deleted: int


# ---- runs ---------------------------------------------------------------------


class EvalCheck(_EvalsBase):
    """A failed check. ``turn_index`` is 0-based; the final gate's is the
    number of turns, and its ``turn_id`` is None."""

    kind: EvalCheckKind
    turn_index: int
    turn_id: Optional[str] = None
    passed: bool
    reason: EvalCheckReason
    expected: Optional[str] = None
    heard: Optional[str] = None
    similarity: Optional[float] = None
    threshold: Optional[float] = None
    limit_ms: Optional[int] = None
    measured_ms: Optional[float] = None


class EvalJudgeView(_EvalsBase):
    state: EvalJudgeState
    reason: Optional[str] = None
    not_judged_reason: Optional[EvalNotJudgedReason] = None
    skipped_reason: Optional[EvalSkippedReason] = None
    judge_version: Optional[str] = None
    judged_at: Optional[str] = None


class EvalVerdict(_EvalsBase):
    result: EvalVerdictResult
    #: Every failed check in call order; ``failed_checks[0]`` is the first.
    failed_checks: List[EvalCheck]
    #: None when the eval had no rubric when the run started.
    judge: Optional[EvalJudgeView] = None
    checked_at: str


class EvalRunCarrier(_EvalsBase):
    integration_id: str
    route_id: str


class EvalRunSummary(_EvalsBase):
    id: str
    eval_id: str
    eval_name: str
    eval_version: int
    run_type: Literal["eval"]
    #: A test-run status: ``pending``, ``running``, ``completed``, ``failed``,
    #: ``cancelled`` or ``awaiting_callback``. Typed ``str`` so a new status
    #: never makes a read raise. A completed run can still be waiting for its
    #: judge: ``verdict.result`` says when it is settled.
    status: str
    outcome: Optional[str] = None
    verdict: EvalVerdict
    started_at: str
    completed_at: Optional[str] = None
    carrier: Optional[EvalRunCarrier] = None
    total_steps: int


class StartEvalRunResult(_EvalsBase):
    message: str
    run: EvalRunSummary


class EvalTimingCheck(_EvalsBase):
    limit_ms: int
    passed: bool
    measured_ms: Optional[float] = None


class EvalTurnTiming(_EvalsBase):
    """The runner's figures for one reply. A None figure means nothing was heard."""

    reply_latency_ms: Optional[float] = None
    dead_air_ms: Optional[float] = None
    dead_air_start_ms: Optional[float] = None
    window_ms: float
    closed_by: str
    clip_end_source: str


class EvalTurnChecks(_EvalsBase):
    reply_latency: Optional[EvalTimingCheck] = None
    dead_air: Optional[EvalTimingCheck] = None


class EvalGateResult(_EvalsBase):
    """A gate as it was run: the gate plus what was heard."""

    expected: str
    threshold: float
    timeout: int
    outcome: EvalGateOutcome
    heard: Optional[str] = None
    similarity: Optional[float] = None


class EvalRunTurnDetail(_EvalsBase):
    index: int
    turn_id: str
    say: str
    gate: EvalGateResult
    assertions: Optional[EvalTurnAssertions] = None
    timing: Optional[EvalTurnTiming] = None
    checks: EvalTurnChecks


class EvalRunDetail(EvalRunSummary):
    error_message: Optional[str] = None
    audio_id: Optional[str] = None
    call_metadata: Optional[Any] = None
    turns: List[EvalRunTurnDetail]
    final_gate: EvalGateResult
