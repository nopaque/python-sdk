"""Evals resource - /testing/evals and /testing/evals/{id}/runs.

Every method needs the ``evals`` feature enabled for the workspace. While it
is off, each one raises :class:`nopaque.PermissionError` with
``code == "FEATURE_NOT_ENABLED"``.
"""
from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional, Union

from .._pagination import AsyncPaginator, Page, SyncPaginator
from .._polling import wait_for_async, wait_for_sync
from .._request_options import RequestOptions, without_retries
from .._resource import AsyncResource, SyncResource, seg
from ..models.audio import SpeechSettings
from ..models.evals import (
    DeleteEvalResult,
    Eval,
    EvalList,
    EvalRunDetail,
    EvalRunSummary,
    EvalSaveResult,
    StartEvalRunResult,
)

VoiceSettingsInput = Union[SpeechSettings, Dict[str, Any]]


def _eval_body(
    *,
    version: Optional[int],
    name: str,
    phone_number: str,
    voice_id: str,
    turns: List[Dict[str, Any]],
    final_gate: Optional[Dict[str, Any]],
    carrier_route_id: Optional[str],
    voice_settings: Optional[VoiceSettingsInput],
    background_noise: Optional[str],
    rubric: Optional[str],
) -> dict:
    body: dict = {}
    if version is not None:
        body["version"] = version
    body["name"] = name
    body["phoneNumber"] = phone_number
    body["voiceId"] = voice_id
    body["turns"] = list(turns)
    if final_gate is not None:
        body["finalGate"] = final_gate
    if carrier_route_id is not None:
        body["carrierRouteId"] = carrier_route_id
    if voice_settings is not None:
        body["voiceSettings"] = SpeechSettings.model_validate(voice_settings).model_dump(
            exclude_none=True
        )
    if background_noise is not None:
        body["backgroundNoise"] = background_noise
    if rubric is not None:
        body["rubric"] = rubric
    return body


def _runs_params(
    *, limit: Optional[int], cursor: Optional[str], next_token: Optional[str]
) -> dict:
    params: dict = {}
    if limit is not None:
        params["limit"] = limit
    if cursor is not None:
        params["cursor"] = cursor
    elif next_token is not None:
        params["cursor"] = next_token
    return params


def _apply_cursor(params: dict) -> dict:
    """The paginator injects ``nextToken``; the route reads ``cursor``."""
    p = dict(params)
    if "nextToken" in p:
        p["cursor"] = p.pop("nextToken")
    return p


def _runs_page(raw: dict) -> dict:
    return {"items": raw.get("runs", []), "nextToken": raw.get("nextCursor")}


def _settled(run: EvalRunDetail) -> bool:
    # The status alone is not enough: the judge can still be pending after
    # the call has completed.
    return run.verdict.result != "PENDING"


class EvalsResource(SyncResource):
    """Synchronous /testing/evals endpoints.

    Requires the ``evals`` feature for the workspace: while it is off every
    method raises :class:`nopaque.PermissionError` with
    ``code == "FEATURE_NOT_ENABLED"``. :meth:`run` places a real, billed call.
    """

    def list(self, *, request_options: RequestOptions | None = None) -> EvalList:
        """Every eval in the workspace, newest first. The route is not paginated."""
        raw = self._transport.request(
            "GET", "/testing/evals", request_options=request_options
        )
        return EvalList.model_validate(raw)

    def create(
        self,
        *,
        name: str,
        phone_number: str,
        voice_id: str,
        turns: List[Dict[str, Any]],
        final_gate: Dict[str, Any] | None = None,
        carrier_route_id: str | None = None,
        voice_settings: VoiceSettingsInput | None = None,
        background_noise: str | None = None,
        rubric: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> EvalSaveResult:
        """Create an eval and generate a speech clip for each turn.

        **Saving generates speech**, which counts against the workspace's
        monthly character limit. It places no call. It is never retried
        automatically: pass ``request_options={"max_retries": n}`` to opt in.

        ``turns`` (1-30) and ``final_gate`` are plain dicts in the API's
        camelCase JSON shape, sent as given, for example::

            {"gate": {"expected": "How can I help?", "threshold": 90, "timeout": 30},
             "say": "I'd like to check my balance.",
             "assertions": {"maxResponseLatencyMs": 3000, "maxDeadAirSecs": 2}}

        A gate's ``threshold`` (0-100) defaults to 90 and its ``timeout``
        (whole seconds, 1-120) to 30. ``voice_id`` is one of
        ``testing.list_voices()``; ``voice_settings`` (``speed``, ``volume``,
        ``emotion``) applies to Ultra voices only. ``background_noise`` is
        ``cafe``, ``street``, ``home`` or ``wind``. ``rubric`` (at most 4000
        characters) is what the judge checks the call against. An eval without
        ``final_gate`` saves but cannot be run.

        A clip that could not be generated leaves the eval saved with
        ``ready=False``; ``failed_turns`` says which, and saving again
        retries only those.
        """
        raw = self._transport.request(
            "POST",
            "/testing/evals",
            json=_eval_body(
                version=None,
                name=name,
                phone_number=phone_number,
                voice_id=voice_id,
                turns=turns,
                final_gate=final_gate,
                carrier_route_id=carrier_route_id,
                voice_settings=voice_settings,
                background_noise=background_noise,
                rubric=rubric,
            ),
            request_options=without_retries(request_options),
        )
        return EvalSaveResult.model_validate(raw)

    def get(self, eval_id: str, *, request_options: RequestOptions | None = None) -> Eval:
        raw = self._transport.request(
            "GET", f"/testing/evals/{seg(eval_id)}", request_options=request_options
        )
        return Eval.model_validate(raw)

    def update(
        self,
        eval_id: str,
        *,
        version: int,
        name: str,
        phone_number: str,
        voice_id: str,
        turns: List[Dict[str, Any]],
        final_gate: Dict[str, Any] | None = None,
        carrier_route_id: str | None = None,
        voice_settings: VoiceSettingsInput | None = None,
        background_noise: str | None = None,
        rubric: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> EvalSaveResult:
        """Replace the whole eval (PUT): a field left out is removed.

        ``version`` is the version you read; if the eval changed since, this
        raises :class:`nopaque.ConflictError` with ``code == "VERSION_CONFLICT"``.
        A turn keeps its clip by sending back its ``id`` in ``turns``; a turn
        without one is new. Clips are generated for new or changed turns, as
        in :meth:`create`, and count against the monthly character limit.
        Never retried automatically.
        """
        raw = self._transport.request(
            "PUT",
            f"/testing/evals/{seg(eval_id)}",
            json=_eval_body(
                version=version,
                name=name,
                phone_number=phone_number,
                voice_id=voice_id,
                turns=turns,
                final_gate=final_gate,
                carrier_route_id=carrier_route_id,
                voice_settings=voice_settings,
                background_noise=background_noise,
                rubric=rubric,
            ),
            request_options=without_retries(request_options),
        )
        return EvalSaveResult.model_validate(raw)

    def delete(
        self, eval_id: str, *, request_options: RequestOptions | None = None
    ) -> DeleteEvalResult:
        """Delete the eval and every clip it owns. Its past runs stay listed."""
        raw = self._transport.request(
            "DELETE", f"/testing/evals/{seg(eval_id)}", request_options=request_options
        )
        return DeleteEvalResult.model_validate(raw)

    def run(
        self, eval_id: str, *, request_options: RequestOptions | None = None
    ) -> StartEvalRunResult:
        """Start a run of the eval: **this places a real phone call**.

        The call is billed as standard testing. It is never retried
        automatically: pass ``request_options={"max_retries": n}`` to opt in.
        The request has no body. Follow the returned run with
        :meth:`wait_for_run`.

        Raises :class:`nopaque.ConflictError` with ``code`` ``EVAL_NOT_READY``
        (a turn has no clip: save the eval again), ``EVAL_NO_FINAL_GATE`` or
        ``EVAL_CLIP_MISSING``. A 402 (minutes or subscription) is a
        :class:`nopaque.NopaqueAPIError` whose body carries ``errorCode``, not
        ``code``, so ``error.code`` is None for it; read
        ``error.response.json()["errorCode"]``.
        """
        raw = self._transport.request(
            "POST",
            f"/testing/evals/{seg(eval_id)}/runs",
            request_options=without_retries(request_options),
        )
        return StartEvalRunResult.model_validate(raw)

    def list_runs(
        self,
        eval_id: str,
        *,
        limit: int | None = None,
        cursor: str | None = None,
        next_token: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> SyncPaginator[EvalRunSummary]:
        """Iterate the eval's runs, newest first, following ``nextCursor``."""
        path = f"/testing/evals/{seg(eval_id)}/runs"

        def fetch(p: dict) -> dict:
            raw = self._transport.request(
                "GET", path, params=_apply_cursor(p), request_options=request_options
            )
            return _runs_page(raw)

        return SyncPaginator(
            fetch_page=fetch,
            params=_runs_params(limit=limit, cursor=cursor, next_token=next_token),
            model_cls=EvalRunSummary,
        )

    def list_runs_page(
        self,
        eval_id: str,
        *,
        limit: int | None = None,
        cursor: str | None = None,
        next_token: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> Page[EvalRunSummary]:
        """One page of runs. ``limit`` is 1-50 (server default 20); pass the
        returned ``next_token`` as ``cursor`` for the next page."""
        raw = self._transport.request(
            "GET",
            f"/testing/evals/{seg(eval_id)}/runs",
            params=_runs_params(limit=limit, cursor=cursor, next_token=next_token),
            request_options=request_options,
        )
        items = [EvalRunSummary.model_validate(i) for i in raw.get("runs", [])]
        return Page(items=items, next_token=raw.get("nextCursor"))

    def get_run(
        self, eval_id: str, run_id: str, *, request_options: RequestOptions | None = None
    ) -> EvalRunDetail:
        raw = self._transport.request(
            "GET",
            f"/testing/evals/{seg(eval_id)}/runs/{seg(run_id)}",
            request_options=request_options,
        )
        return EvalRunDetail.model_validate(raw)

    def wait_for_run(
        self,
        eval_id: str,
        run_id: str,
        *,
        timeout: float = 600.0,
        poll_interval: float = 5.0,
        on_update: Callable[[EvalRunDetail], None] | None = None,
        request_options: RequestOptions | None = None,
    ) -> EvalRunDetail:
        """Poll :meth:`get_run` until ``verdict.result`` is not ``PENDING``.

        A run whose call has completed can still be waiting for its judge, so
        the status alone does not settle it. Raises
        :class:`nopaque.NopaqueTimeoutError` after ``timeout`` seconds; the
        run itself carries on.
        """

        def fetch() -> EvalRunDetail:
            return self.get_run(eval_id, run_id, request_options=request_options)

        return wait_for_sync(
            fetch=fetch,
            is_terminal=_settled,
            timeout=timeout,
            initial_interval=poll_interval,
            on_update=on_update,
        )


class AsyncEvalsResource(AsyncResource):
    """Asynchronous /testing/evals endpoints. See :class:`EvalsResource`."""

    async def list(self, *, request_options: RequestOptions | None = None) -> EvalList:
        """Every eval in the workspace, newest first. The route is not paginated."""
        raw = await self._transport.request(
            "GET", "/testing/evals", request_options=request_options
        )
        return EvalList.model_validate(raw)

    async def create(
        self,
        *,
        name: str,
        phone_number: str,
        voice_id: str,
        turns: List[Dict[str, Any]],
        final_gate: Dict[str, Any] | None = None,
        carrier_route_id: str | None = None,
        voice_settings: VoiceSettingsInput | None = None,
        background_noise: str | None = None,
        rubric: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> EvalSaveResult:
        """Async variant of :meth:`EvalsResource.create`.

        **Saving generates speech** and counts against the monthly character
        limit. ``turns`` and ``final_gate`` are dicts in the API's camelCase
        JSON shape, sent as given. Never retried automatically.
        """
        raw = await self._transport.request(
            "POST",
            "/testing/evals",
            json=_eval_body(
                version=None,
                name=name,
                phone_number=phone_number,
                voice_id=voice_id,
                turns=turns,
                final_gate=final_gate,
                carrier_route_id=carrier_route_id,
                voice_settings=voice_settings,
                background_noise=background_noise,
                rubric=rubric,
            ),
            request_options=without_retries(request_options),
        )
        return EvalSaveResult.model_validate(raw)

    async def get(
        self, eval_id: str, *, request_options: RequestOptions | None = None
    ) -> Eval:
        raw = await self._transport.request(
            "GET", f"/testing/evals/{seg(eval_id)}", request_options=request_options
        )
        return Eval.model_validate(raw)

    async def update(
        self,
        eval_id: str,
        *,
        version: int,
        name: str,
        phone_number: str,
        voice_id: str,
        turns: List[Dict[str, Any]],
        final_gate: Dict[str, Any] | None = None,
        carrier_route_id: str | None = None,
        voice_settings: VoiceSettingsInput | None = None,
        background_noise: str | None = None,
        rubric: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> EvalSaveResult:
        """Async variant of :meth:`EvalsResource.update`: a full replacement
        (PUT), conditional on ``version``. Never retried automatically."""
        raw = await self._transport.request(
            "PUT",
            f"/testing/evals/{seg(eval_id)}",
            json=_eval_body(
                version=version,
                name=name,
                phone_number=phone_number,
                voice_id=voice_id,
                turns=turns,
                final_gate=final_gate,
                carrier_route_id=carrier_route_id,
                voice_settings=voice_settings,
                background_noise=background_noise,
                rubric=rubric,
            ),
            request_options=without_retries(request_options),
        )
        return EvalSaveResult.model_validate(raw)

    async def delete(
        self, eval_id: str, *, request_options: RequestOptions | None = None
    ) -> DeleteEvalResult:
        raw = await self._transport.request(
            "DELETE", f"/testing/evals/{seg(eval_id)}", request_options=request_options
        )
        return DeleteEvalResult.model_validate(raw)

    async def run(
        self, eval_id: str, *, request_options: RequestOptions | None = None
    ) -> StartEvalRunResult:
        """Async variant of :meth:`EvalsResource.run`: **places a real, billed
        phone call**. Never retried automatically. A 402 carries ``errorCode``,
        not ``code``, so ``error.code`` is None for it.
        """
        raw = await self._transport.request(
            "POST",
            f"/testing/evals/{seg(eval_id)}/runs",
            request_options=without_retries(request_options),
        )
        return StartEvalRunResult.model_validate(raw)

    def list_runs(
        self,
        eval_id: str,
        *,
        limit: int | None = None,
        cursor: str | None = None,
        next_token: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> AsyncPaginator[EvalRunSummary]:
        """Iterate the eval's runs, newest first, following ``nextCursor``."""
        path = f"/testing/evals/{seg(eval_id)}/runs"

        async def fetch(p: dict) -> dict:
            raw = await self._transport.request(
                "GET", path, params=_apply_cursor(p), request_options=request_options
            )
            return _runs_page(raw)

        return AsyncPaginator(
            fetch_page=fetch,
            params=_runs_params(limit=limit, cursor=cursor, next_token=next_token),
            model_cls=EvalRunSummary,
        )

    async def list_runs_page(
        self,
        eval_id: str,
        *,
        limit: int | None = None,
        cursor: str | None = None,
        next_token: str | None = None,
        request_options: RequestOptions | None = None,
    ) -> Page[EvalRunSummary]:
        raw = await self._transport.request(
            "GET",
            f"/testing/evals/{seg(eval_id)}/runs",
            params=_runs_params(limit=limit, cursor=cursor, next_token=next_token),
            request_options=request_options,
        )
        items = [EvalRunSummary.model_validate(i) for i in raw.get("runs", [])]
        return Page(items=items, next_token=raw.get("nextCursor"))

    async def get_run(
        self, eval_id: str, run_id: str, *, request_options: RequestOptions | None = None
    ) -> EvalRunDetail:
        raw = await self._transport.request(
            "GET",
            f"/testing/evals/{seg(eval_id)}/runs/{seg(run_id)}",
            request_options=request_options,
        )
        return EvalRunDetail.model_validate(raw)

    async def wait_for_run(
        self,
        eval_id: str,
        run_id: str,
        *,
        timeout: float = 600.0,
        poll_interval: float = 5.0,
        on_update: Callable[[EvalRunDetail], None] | None = None,
        request_options: RequestOptions | None = None,
    ) -> EvalRunDetail:
        """Async variant of :meth:`EvalsResource.wait_for_run`: settled when
        ``verdict.result`` is not ``PENDING``."""

        async def fetch() -> EvalRunDetail:
            return await self.get_run(eval_id, run_id, request_options=request_options)

        return await wait_for_async(
            fetch=fetch,
            is_terminal=_settled,
            timeout=timeout,
            initial_interval=poll_interval,
            on_update=on_update,
        )
