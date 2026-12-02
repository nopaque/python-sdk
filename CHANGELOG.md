# Changelog

All notable changes to this project will be documented in this file.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.17.0] - 2026-12-02

### Added

- `client.evals` (sync and async) for the eval routes now on the API-key
  gateway: `list()`, `create()`, `get()`, `update()` (a full replacement,
  conditional on `version`), `delete()`, `run()`, `list_runs()` /
  `list_runs_page()` (following `nextCursor`), `get_run()` and
  `wait_for_run()`, which polls until `verdict.result` is not `PENDING`.
  The workspace needs the `evals` feature; otherwise every method raises
  `PermissionError` with `code == "FEATURE_NOT_ENABLED"`. Saving generates
  speech against the monthly character limit and `run()` places a real,
  billed call, so `create()`, `update()` and `run()` are never retried
  automatically.
- Models for evals and their runs, exported from `nopaque`: `Eval`,
  `EvalSaveResult`, `EvalSummary`, `EvalList`, `DeleteEvalResult`,
  `StartEvalRunResult`, `EvalRunSummary`, `EvalRunDetail`, `EvalVerdict`,
  `EvalCheck`, `EvalJudgeView` and their parts, with `Literal` aliases for
  the closed sets (`EvalVerdictResult`, `EvalClipErrorCode` and others).
- `examples/evals.py`.

## [0.16.0] - 2026-11-16

### Changed

- Docs only: `testing.configs.create()` says that a step's `id` may be left
  out (the API generates one) and that every step on a returned config has
  it. This follows the OpenAPI document, which now describes a step as sent
  (`TestStepInput`, `id` optional) separately from a step as stored
  (`TestStep`, `id` required). No behaviour changes: `steps` was and is a
  list of plain dicts, sent as given.

## [0.15.0] - 2026-11-12

### Fixed

Response models that did not match what the API sends. Each was checked
against the api handler code, which in places disagrees with the OpenAPI
document; tests now parse a response built from the handler for every
endpoint below.

- **These raised `ValidationError` on every real response** and now parse:
  - `compliance.get_catalogue()`: `catalogue.version` is an `int`,
    `catalogue.regulations` is a dict keyed by regulation key (new
    `ComplianceRegulation` fields `name`, `jurisdiction`, `url`, `full_ref`,
    `in_force`, `in_force_phases`, `notes`, `sectors`), and each
    `ComplianceTest` has `name`, `summary`, `channels`, `sectors`,
    `jurisdictions`, `mission`, `pass_` (`pass` on the wire), `fail`,
    `covers` (new `ComplianceCoversEntry`) and `probe_count`;
    `regulation_keys` is now a property derived from `covers`. The response
    gains `compliance_seconds_available`, which the API sends instead of
    `s2stest_seconds_available` and which is `None` on paid tiers.
  - `compliance.get_report()`: `ComplianceReport` is `workspace_id`,
    `phone_number`, `catalogue_version`, `summary` (`ran`, `passed`,
    `failed`, `total`), `regulations` (one `ComplianceRegulationSection` per
    regulation with its own `summary` and `tests`, each test carrying its
    `last_run`, or `None` if not run) and `metadata`. New models
    `ComplianceReportTest`, `ComplianceLastRun`, `CompliancePassEvidence`,
    `ComplianceFailEvidence`, `ComplianceSectionSummary` and
    `ComplianceReportMetadata`.
  - `compliance.rerun()` returns the new `ComplianceRerunResponse`
    (`run_id`), which is what the API sends, instead of a `MissionTestRun`.
  - `mission_tests.get_defaults()`: `MissionTestDefaults` is the sector
    catalogue, `schema_version` and `sectors`, each with `missions` (`id`,
    `label`, `default_acceptance`). New models `MissionDefaultsSector` and
    `MissionDefaultsMission`.
  - `mapping.tree()`: `TreeNode.path` is a `List[str]` (`[]` for the root),
    and `step_type` is a plain `str` so voice-agent turns (`"s2s_node"`)
    parse. `TreeNode` gains `full_transcript`, `audio_id`, `menus` (new
    `TreeMenu`, `TreeMenuOption`), `skip_reason`, `original_step_id` and
    `repeat_reason`.
- `mapping.steps()`: `MappingStep.step_id` was always `None` (the API sends
  `id`); it is now filled from `id`.
- `enrichment.get()`: a completed enrichment is returned by the API as the
  result itself, unwrapped, so `results` and `status` were always `None`.
  Both response forms are now read into `EnrichmentResult`: `results` holds
  the result, `status` is `"completed"` for an unwrapped one, `job_id`,
  `run_id` and `type` are filled from the request, and the record form's
  `enrichment_id`, `enrichment_type`, `data`, `error` and `completed_at`
  are typed. The unwrapped fields stay readable as extras, as before.
- `enrichment.token_usage()`: the API sends `{runId, services, total}`. New
  fields `services` (dict of the new `ServiceTokenUsage`) and `total` (new
  `TokenUsageTotals`); `job_id` is filled from the request, and `usage`,
  always `None` before, is filled from the same numbers.
- `load_testing.status()`: `LoadTestStatus` gains `current_second`,
  `total_seconds`, `progress_percent`, `stats` (new `LoadTestRunStats`,
  `LoadTestQualitySummary`, `LoadTestPercentiles`), `name`, the config and
  group ids, the timestamps, `abort_reason`, `error_message` and `config`.
  `progress` is never sent and stays `None`.
- `sweeps.get_run()` and the sweep-run lists: `SweepRun` gains `summary`
  (new `SweepRunSummary`), `test_run_ids`, `test_runs` (new
  `SweepRunTestRun`, on `get_run()` only), `triggered_by`, `schedule_id`,
  `workspace_id` and `created_by`. `results`, `passed`, `failed`,
  `pass_rate` and `total_combinations` are never sent and stay `None`.
- `sweeps.wait_for_run()` now stops on `"partial"` (every test run
  finished, some failed). It used to poll until the timeout.

### Added

- `audio.create_upload_url()` and `audio.upload()` take `metadata`, a dict
  stored on the audio row (the app shows `metadata["displayName"]` as the
  file's name). Only sent when given.

### Changed

These change types that could never be read from a real response, so no
working code depended on them, but code that names the old fields or
annotates with them will need updating:

- `compliance.rerun()` returns `ComplianceRerunResponse`, not
  `MissionTestRun`.
- `ComplianceCatalogue.regulations` is a dict, not a list;
  `ComplianceCatalogue.version` and `ComplianceReport.catalogue_version`
  are `int`. `ComplianceRegulation` loses `key`, `label` and `test_ids`;
  `ComplianceTest` loses `title` and its `regulation_keys` field (now a
  property). `ComplianceReport` loses `sections`, and
  `ComplianceReportSummary` and `ComplianceRegulationSection` have the
  report's real fields. `ComplianceTestVerdict` and
  `ComplianceTestEvidence` are no longer used by any response and are kept
  only so imports keep working.
- `MissionTestDefaults` loses `sector`, `mission`, `acceptance` and
  `catalogue_version`.
- `TreeNode.path` is `List[str]`, not `Optional[str]`; `TreeNode.step_type`
  is `Optional[str]`, not a `Literal`.

## [0.14.0] - 2026-11-12

### Added

API coverage for features the SDK had fallen behind on. Every method has a
sync and an async form, and the names match the Node SDK's. Ids in the new
methods are URL-encoded into the path. `numbers.order()`, `audio.generate()`
and `batches.rerun()` are never retried automatically; pass
`request_options={"max_retries": n}` to opt in.

- Load-test reports on `load_testing`: `create_report()`, `list_reports()`,
  `list_reports_page()`, `get_report()`, `delete_report()` and
  `get_report_file_url(report_id, pack)` (`/testing/reports`). New models
  `Report`, `ReportFile`, `ReportCounts`, `ReportFileDownload` and the
  `ReportPack` alias.
- Load-test exports on `load_testing`: `create_export(run_id)`,
  `list_exports(run_id)` and `get_export(run_id, export_id)`
  (`/testing/load-tests/{id}/exports`). New model `LoadTestExport`.
- Load-test failure patterns on `load_testing`:
  `get_failure_patterns(run_id)`, `reclassify_failure_patterns(run_id)`,
  `list_failure_pattern_calls(run_id, pattern_id)` and
  `list_failure_pattern_calls_page()`, each with an optional `scope`
  (`group` or `lane`). New models `LoadTestFailurePatterns`,
  `FailurePattern`, `FailurePatternCall`, `ReclassifyFailurePatternsResponse`
  and the timeline and lane models.
- Digital testing connectors (beta) on `digital_testing`:
  `create_connector()`, `list_connectors()`, `list_connectors_page()`,
  `get_connector()`, `update_connector()`, `delete_connector()` and
  `list_connector_types()`. `type` is a `DigitalConnectorType`: `web-widget`,
  `connect-chat`, `http-json`, `lex-v2` or `direct-line`. New models `DigitalConnector`,
  `ConnectorTypeDescriptor`, `ConnectorFormField`, `ConnectorCrossAccount`.
- Numbers, a new `numbers` resource on both clients: `list()`,
  `list_available()`, `get_requirements()`, `order()`, `get_order()`,
  `update()` and `release()` (`/numbers`). **`order()` spends money**: a
  number carries a monthly charge, and repeating an order buys a second
  number. New models
  `PhoneNumber`, `NumberList`, `NumberAllowance`, `AvailableNumbers`,
  `NumberRequirements`, `NumberOrder`, `NumberOrderStatus`, `NumberRelease`
  and the `NumberType`, `NumberUse` and `OrderablePhoneNumberType` aliases.
- `audio.generate()` (`POST /audio/generate`) speaks text in an enabled voice
  and stores it as a voice clip. **It is billed** per character. New models
  `GeneratedSpeech` and `SpeechSettings`.
- `batches.rerun(batch_run_id)` (`POST /testing/batch-runs/{id}/rerun`)
  re-runs the failed tests of a batch run as a new batch run. **It places real
  calls.** New model `BatchMember` and the `BatchRunStatus` alias. `BatchRun` gains `workspace_id`, `test_run_ids`,
  `summary`, `triggered_by` and `parent_batch_run_id`.
- `testing.check_destination()` (`POST /testing/destination-check`): would a
  number be dialled, and why not. Nothing is dialled. New model
  `DestinationCheck`.
- `testing.get_voice_sample(voice_id)`
  (`GET /testing/voices/{voiceId}/sample`). New model `VoiceSample`; `Voice`
  gains `has_sample`.
- `testing.list_languages()` (`GET /languages`): both language sets with
  labels and defaults. New model `LanguageCatalogue` and its set and entry
  models.
- `mission_tests.get_analyses(run_id)`
  (`GET /testing/mission-tests/{id}/analyses`): the newest post-call analysis
  of each type. New models `MissionTestAnalyses`, `MissionTestAnalysesByType`
  and `TestRunAnalysis`.

### Fixed

- `batches.wait_for_run()` waited out its timeout on a run that finished
  `partial` (some tests passed, some failed). `partial` is now terminal.

- A POST could be sent twice. The transport treated any connection-level
  failure as "never sent", including a response that failed to arrive after
  the API had accepted the request, and retried it. That could repeat a
  billed call such as a test run, a number order or a speech generation. Now
  only a failed connect is retried for a POST; a read or protocol error is
  raised as `APIConnectionError` without a retry. GET, PUT, PATCH and DELETE
  are unchanged.

### Changed

- CI runs on `ubuntu-24.04` rather than `ubuntu-latest`, which moved to an
  image with no Python 3.9 build.

## [0.13.0] - 2026-10-26

### Added

- Language selection, which was not on the SDK surface at all: `language` was
  absent from every resource method, so an SDK caller could not pick one and
  was locked to the default English.
  - `testing.configs.create()` / `update()` take `language`, the language the
    call audio is **transcribed** in. Only sent when you pass it, so omitting
    it on `update()` leaves the saved value untouched. `TestConfig` gains
    `language` so it can be read back.
  - `mission_tests.create()` takes `language`, the language the **call** is
    held in. `MissionTestRun` and `MissionTestRunResponse` gain `language`.
  - Two new exported `Literal` aliases, because these are two different sets
    and mixing them up is a 400: `TranscriptionLanguage` (standard tests and
    mapping; defaults to `en-GB`) and `CallLanguage` (mission tests; absent
    means English). Bare `en` is valid as a *call* language but rejected as a
    transcription language, which needs a region (`en-GB`).
  - `MappingJobConfig.language` keeps its `str` type but is now documented:
    the accepted values are the `TranscriptionLanguage` codes.
  - The aliases are **strict on write, lenient on read**. The `language=`
    parameters on the create/update methods are typed to the `Literal`, so a
    typo fails before a request is sent. The fields you read back
    (`TestConfig.language`, `MissionTestRun.language`,
    `MissionTestRunResponse.language`, `MappingJobConfig.language`) stay
    `str`, so a row holding a code this SDK version does not know still
    parses rather than raising -- the same reason `MissionTestStatus` keeps
    `"queued"`.

## [0.12.0] - 2026-10-25

### Added

- `testing.configs.create()` / `update()` take every field the API accepts:
  `description`, `type` (`"standard"` / `"parameterized"`), `profile_id`,
  `required_parameters`, `schedule_id` and `max_duration_secs`, alongside the
  existing `name`, `phone_number`, `steps` and `carrier_route_id`. Only the
  arguments you pass are sent. On `update()`, `schedule_id=None` unlinks the
  schedule and `max_duration_secs=None` resets the ceiling to the tester
  default of 300; omit them to leave them unchanged.
- `TestConfig` gains `description`, `type`, `profile_id`,
  `required_parameters`, `schedule_id`, `max_duration_secs`, `workspace_id`,
  `version` and `created_by`. These previously arrived only as raw camelCase
  extras.

## [0.11.0] - 2026-10-25

### Added

- Bring your own carrier (invite-only): `testing.carrier_integrations`.
  - `list()` returns the workspace's SIP trunks (`CarrierIntegration`), each
    with its `routes`. `get(integration_id)` returns one trunk.
  - `routes.list(integration_id)`, `routes.get(integration_id, route_id)`,
    `routes.create(integration_id, name=, tech_prefix=, custom_headers=, enabled=)`
    and `routes.update(integration_id, route_id, ...)` manage the trunk's
    routes (`CarrierRoute`).

  `get()`, `routes.list()` and `routes.get()` need the API's per-trunk and
  per-route reads (api#1053). Against an API without them, they get a 404.
- `testing.configs.create()` / `update()` take `carrier_route_id`, which dials
  the config's calls through that carrier route. On `update()`, pass `None` to
  remove it. `TestConfig` gains `carrier_route_id`.
- `TestRun` (and so `TestRunDetails`) gains `carrier` (`TestRunCarrier`:
  `integration_id`, `route_id`), the route the run was dialled through, and
  `call_telemetry` (`CallTelemetry`). The hang-up outcome is in
  `call_telemetry.telephony` (`hangupCause`, `hangupSource`, `sipHangupCause`).

## [0.10.0] - 2026-10-15

### Added

- `mission_tests.list()` / `list_page()` take server-side filters:
  - `kind`: `"freeform"` (missions) or `"compliance"`.
  - `config_id`: only runs launched from that mission test config. Needs the
    API's `configId` filter (api#1004); an API without it ignores the
    parameter and returns all runs.
  - `q`: case-insensitive text search on the run's sector or mission.
  - `phone_number`: substring match on the number called.
  - `tags`: runs whose config has any of these tags (a string or a list).

  Filters apply on every page, so a match deep in the history is still found.

## [0.9.1] - 2026-10-15

### Fixed

- `mission_test_configs.list()` / `list_page()` returned nothing. The API
  responds with `{configs, nextCursor}`, but the SDK read `items`, so every
  call came back empty whatever the filters.
- `mission_tests.list()` / `list_page()` returned nothing, for the same
  reason (`runs` rather than `items`). The paginator also sent `nextToken`
  where the API expects `cursor`, and read `nextToken` where it returns
  `nextCursor`, so only the first page could ever be fetched.
- `compliance.list_reports()` / `list_reports_page()` returned nothing
  (`audits` rather than `items`). The API nests the counts under `summary`;
  they are still exposed as `passed`, `failed` and `total`.
- `MissionTestRun` failed to validate real runs. Only the API's required
  fields (`id`, `workspace_id`, `status`) are now required. `profile` accepts
  the profile ID string the API sends, and `status` accepts `"pending"`. It
  also gains `test_type`, `started_at`, `completed_at`, `phone_number`,
  `config_id`, `voice_id`, `passed`, `pass_reasoning`, `pass_evidence` and
  `error_message`.

## [0.9.0] - 2026-10-11

### Changed

- `audio.create_upload_url` now requires `size_bytes`, the exact file size in
  bytes. The API has refused upload URLs without it since v0.50.0, so a call
  that left it out already failed with a 400. `audio.upload` was unaffected
  because it always sent the size.

### Removed

- `CallTelemetry.cost` is gone. The API no longer returns nopaque's own carrier
  cost on mapping runs (`telnyxTotalUsd`, `telnyxCostParts`,
  `computedDurationSecs`, `computedPerMinuteRateUsd`, `computedCostUsd`), so
  the model no longer declares the field.

## [0.8.0] - 2026-09-30

### Fixed

- An error body carrying `message` instead of `error` now surfaces its text.
  API Gateway's own 401, 403 and 429 responses, and a few older handlers, send
  `message`; the SDK read only `error`, so those errors showed as just
  `HTTP 403` with no reason.

### Added

- `client.surveys`, for survey tests (`/testing/survey-*`). A survey test claims
  one of the workspace's numbers and arms a respondent on it; the customer's
  survey platform then sends its survey to that number.
  - `surveys.start()`, `stop()` and `list()` for live tests. `start()` takes
    `sender`, the number the survey platform sends from, and sends it as
    `endUserE164`.
  - `surveys.wait_for_result()` polls until the transcript is settled
    (`capture.status` of `final` or `failed`). The result row is written a few
    seconds after the start, so a 404 is treated as "not yet" for
    `not_found_grace` seconds (default 60). With no `timeout`, it waits until
    10 minutes past the test's window.
  - `surveys.results` (`list`, `list_page`, `get`) and `surveys.configs`
    (`create`, `list`, `get`, `update`, `delete`).
  - Models: `SurveyRunStarted`, `SurveyRun`, `SurveyRunList`, `SurveyResult`,
    `SurveyResultSummary`, `SurveyTurn`, `SurveyCapture`, `SurveyTestConfig`,
    `SurveyTestConfigListItem` and the request and literal types.

## [0.7.0] - 2026-08-19

### Fixed

- `wait_for_run()` could return before the run's verdict was written, giving
  `outcome` of `None` and no step results on a run that had actually passed.
  A re-fetch of the same id moments later returned the real verdict. The
  container emits `run_status_changed{status:'completed'}` and
  `run_completed{outcome}` as separate SQS messages with no ordering
  guarantee, and the API skips undefined fields on write, so a status-only
  message marks the run terminal with no outcome. Polling keyed on `status`
  alone, so it returned that intermediate row. `completed` now also requires a
  decided verdict; `failed` and `cancelled` still settle immediately, since
  neither carries one.
- The testing alias table is computed rather than hand-listed, matching the
  change made to `mapping.py`, `scheduler.py` and `profiles.py`. The previous
  dict fell back to the unchanged name on a miss, so any field without an
  entry failed to bind from the camelCase response and leaked through as a raw
  extra — `run.stepResults` instead of `run.step_results`.

### Added

- `TestStepResult` and `TestRunDetails`. `testing.runs.get()` and
  `wait_for_run()` return `TestRunDetails` — the run row plus `step_results`,
  `full_transcript` and an inline `config` snapshot, all of which the API has
  always sent and neither SDK declared.
  - Named `TestStepResult`, not `StepResult`: the latter is already exported
    for mapping and is an unrelated shape.

## [0.6.0] - 2026-08-19

### Fixed

- `TestRun.outcome` replaces `TestRun.result`. The API has never sent a
  `result` field, so `run.result` was `None` on every run including passing
  ones. The real field is `outcome`, with uppercase values
  `PASS | FAIL | ERROR | INCONCLUSIVE | pending`. `TestRunListItem` and the
  aggregate models already had `outcome`; only the full `TestRun` had drifted.
  Because the models set `extra="allow"`, the wrong field read as `None`
  instead of raising — the failure was silent in both directions.
- `ProfileItem` is now the discriminated union the API returns, keyed on
  `type`: `ProfileVoiceItem` (`audio_id`) or `ProfileDataItem`
  (`dataset_id` + `item_id`). It was `{id, label, value}` with `label` and
  `value` both required. `value` exists on neither variant and `label` is
  deprecated server-side, so `profiles.list()` raised a pydantic
  `ValidationError` on real workspace data. `openapi.yaml` had this right as a
  `oneOf`; the SDK was the drifted surface.
- `profiles.add_item()`, `update_item()` and `delete_item()` return the updated
  `Profile`, which is what all three routes send. They were annotated as
  returning a `ProfileItem` (and `delete_item` returned `None`).
- `add_item()` now takes `type` plus the matching id field (`audio_id`, or
  `dataset_id` + `item_id`), replacing the invented `value` parameter.
  `update_item()` takes `label` / `description`, the only two the handler reads.
- Removed `Profile.matched_labels`, which appears nowhere in the API.

### Changed

- The profiles alias table is computed rather than hand-listed, matching the
  change made to `mapping.py` and `scheduler.py` in 0.5.0.

## [0.5.0] - 2026-08-18

### Added

- `MappingJobConfig` now carries the full configuration surface the API accepts.
  It previously exposed 9 of 13 fields, and one of the omissions was `vertical`,
  which the API **requires** whenever `mapping_mode` is `dtmf-audio` or
  `full-audio`. Audio mapping jobs were therefore impossible to create from the
  SDK; only `dtmf` worked.
  - `vertical`, `probe_mode`, `repeat_config`, `enrichment_config`.
- New exported models and aliases: `Vertical`, `RepeatBehavior`, `RepeatConfig`,
  `EnrichmentConfig`.

### Fixed

- `RetryConfig.max_retries` was serialised as `max_retries` instead of
  `maxRetries`, so the API ignored it and retry settings never applied. The
  snake_case-to-camelCase alias table was a hand-maintained dict that fell back
  silently to the unchanged name when an entry was missing. All 59 of its
  entries were plain camelisations, so it is now computed rather than listed and
  cannot drift again.

## [0.4.0] - 2026-08-12

### Added

- Digital (chat channel) testing, in beta. Access is limited to beta workspaces
  during the beta period.
  - `client.digital_testing` — create, list, get, cancel and wait for digital test runs.
  - `client.digital_test_configs` — save, update, delete and launch reusable digital test configs.
  - `client.digital_compliance` — list digital compliance audits and fetch a per-target report.
  - `DigitalSample` carries the shapes the API actually returns, which differ
    from the OpenAPI document: `transcript` is a list of `DigitalTranscriptTurn`
    (`role`/`text`/`at`), not a string, and evidence arrives split into
    `pass_evidence` / `fail_evidence` lists of `DigitalEvidence`
    (`condition`/`reason`) — there is no combined `evidence` field.
- `client.testing.list_voices()` — the operator-enabled voices a mission test may
  use, and which one is the default.

All new methods are available on both the sync and async clients.

## [0.3.0] - 2026-07-09

### Added

- Mapping tags. `mapping.create()` and `mapping.update()` accept an optional
  `tags=` list, and `MappingJob` / the new `MappingJobListItem` expose `tags`.
- Filtered, paginated `mapping.list()` / `list_page()`. New optional params:
  `phone_number`, `name`, `profile_id`, `tag`, `status`, `created_after`,
  `created_before`, `sort`, `sort_dir`, `limit`, `cursor`. Returns slim
  `MappingJobListItem` records and paginates on the server's `nextCursor`
  (falling back to `nextToken`).
- `MappingJob` gains `run_number` and a nested `current_run` (`CurrentRun`)
  surfaced by `GET /mapping/{id}`.
- Mapping tree enrichment. `TreeNode` gains `step_type`, `voice_prompt`,
  `menu_label`, `spoken_response`, `probe_category`, `probe_classification`,
  `probe_rationale`, `audio_url`, `duration`, and `input_required`
  (`InputRequired`). `MappingTree` gains `run_number`, `steps` (flat format),
  and the empty-state envelope fields `reason` + `message` with `tree: null` —
  branch on `tree is None`.
- Permissive `CallTelemetry` / `TurnTelemetry` models (all fields optional,
  unknown fields tolerated) for the additive telemetry payloads.
- Filtered, paginated `testing.runs.list()` / `list_page()`. New optional
  params: `run_type`, `outcome`, `phone_number`, `config_id`,
  `catalogue_test_id`, `started_after`, `started_before`, `sort_by`,
  `sort_dir`, `limit`, `cursor`. Returns slim `TestRunListItem` records and
  paginates on `nextCursor`.
- `testing.aggregate_runs(group_by=..., ...)` for `GET /testing/runs/aggregate`,
  returning `TestRunAggregateResponse` (flat `groups` or time-bucketed
  `buckets`).
- `testing.get_mission_test_run(id)` for `GET /testing/mission-test-runs/{id}`,
  returning `MissionTestRunResponse`.
- Mission-test-config tags + partial update. `mission_test_configs.create()`
  accepts optional `tags=`, `description=`, `phone_number=`; new
  `mission_test_configs.update(id, ...)` (PATCH) with `description=None` /
  `tags=None` to clear those attributes.
- Filtered, paginated `mission_test_configs.list()` / `list_page()`. New
  optional params: `name`, `phone_number`, `sector`, `profile_id`, `tag`,
  `created_after`, `created_before`, `sort`, `sort_dir`, `limit`, `cursor`.
  Returns slim `MissionTestConfigListItem` records.

All changes are additive and backward-compatible — existing method signatures
continue to work unchanged. Both the sync (`Nopaque`) and async
(`AsyncNopaque`) clients are updated.

## [0.1.4] - 2026-05-03

### Fixed
- `mapping_mode` placement on `mapping.create()` and `mapping.update()`
  (sync and async). The field is moved into `MappingJobConfig` to match
  what the live API actually accepts (the API reads
  `body.config.mappingMode`, not `body.mappingMode`). Calls in 0.1.3
  passing `mapping_mode=` at the top level were silently being rejected
  by the API as "mappingMode is required".
- `MappingJob` response model also drops the top-level `mapping_mode`
  field for consistency. Read the value from `job.config.mapping_mode`.

### Migration

```python
from nopaque import Nopaque
from nopaque.models.mapping import MappingJobConfig

# Before (0.1.3) — sent the value at the top level; API rejected it.
client.mapping.create(
    name="Main",
    phone_number="+44...",
    mapping_mode="dtmf",
)

# After (0.1.4) — nested under config; API accepts.
client.mapping.create(
    name="Main",
    phone_number="+44...",
    config=MappingJobConfig(mapping_mode="dtmf"),
)
```

`config` is now required on `mapping.create()` because `mapping_mode`
moved into it and the API requires the mode.

## [0.1.3] - 2026-04-19

### Fixed
- Cross-resource response envelope audit. The server uses resource-named
  keys for most list endpoints; the SDK previously assumed a standard
  `{items: [...]}` shape everywhere, so several list endpoints silently
  returned empty results. The following are now aligned with the server:
  - `client.mapping.runs(job_id)` — reads `runs` (was: `items`).
  - `client.mapping.paths(job_id)` — reads `rules` (was: `items`).
  - `client.batches.list()` / `list_page()` — reads `batches`.
  - `client.batches.runs(batch_id)` — reads `runs`.
  - `client.batches.list_runs()` — reads `runs`.
  - `client.sweeps.list()` / `list_page()` — reads `sweeps`.
  - `client.sweeps.runs(sweep_id)` — reads `runs`.
  - `client.sweeps.list_runs()` — reads `runs`.
  - `client.datasets.list()` / `list_page()` — reads `datasets`.
  - `client.load_testing.list()` / `list_page()` — reads `configs`.
  - `client.load_testing.list_runs()` — reads `runs`.
  - `client.scheduler.list()` / `list_page()` — reads `schedules`.
  - `client.audio.list()` / `list_page()` — reads `audioFiles`.
  - `client.profiles.list()` / `list_page()` — reads `profiles`.
  - `client.profiles.find_by_parameters()` — reads `profiles`.
- `client.load_testing.create()` and `client.load_testing.update()` now
  unwrap the server's `{config: {...}}` envelope. Previously, Pydantic
  validation failed when callers tried to read `.id` on the returned
  `LoadTest` because the SDK parsed the envelope itself as the entity.

### Changed (non-breaking)
- `SyncPaginator` / `AsyncPaginator` accept an `items_key: str = "items"`
  option so each resource can declare the key its list endpoint uses.
  Each paginator falls back to `"items"` if the declared key is missing,
  preserving forward-compatibility if the server ever standardizes.

## [0.1.2] - 2026-04-19

### Fixed
- `client.testing.runs.create()` now unwraps the server's `{message, run}`
  response envelope. Previously, validation failed because the SDK tried to
  parse the envelope itself as a `TestRun`, raising
  `pydantic.ValidationError: status — Field required`.
- `client.testing.configs.list()` / `list_page()`,
  `client.testing.jobs.list()` / `list_page()`, and
  `client.testing.runs.list()` / `list_page()` now read the server's actual
  response shape (`{configs: [...]}`, `{jobs: [...]}`, `{runs: [...]}`)
  rather than the never-emitted `{items: [...]}`. All three list methods
  previously returned empty results.

### Changed (breaking vs. 0.1.1)
- `TestRun.id` is now the canonical test-run identifier, matching the
  server's entity shape. The spurious `run_id` field (which was never
  populated) is removed. Callers should use `run.id` instead of
  `run.run_id`, and pass `run.id` to
  `client.testing.runs.wait_for_run()` and `get()`.
- `TestRun.status` is now `Optional[str]` because the newly-created run
  document may not include it until the orchestrator has picked up the
  job. Existing callers will not be affected.

## [0.1.1] - 2026-04-19

### Added
- `client.testing.runs.create()` now accepts `test_config_id=` for ad-hoc runs
  directly from a test config, in addition to the existing `job_id=`. Exactly
  one must be provided; mis-use raises `ValueError`. Matches the underlying
  `POST /testing/runs` endpoint, which has always accepted either.

## [0.1.0] - 2026-04-19

### Added
- Initial release.
- Synchronous (`Nopaque`) and asynchronous (`AsyncNopaque`) clients.
- Full coverage of the API-key-authenticated Nopaque REST API:
  mapping, profiles, testing (configs/jobs/runs), batches, sweeps,
  datasets, load testing, scheduler, enrichment, audio.
- Automatic pagination, polling helpers for long-running jobs,
  one-call audio upload/download.
- Method-aware retry with exponential jitter and `Retry-After` honor.
- Typed exception hierarchy.

[Unreleased]: https://github.com/nopaque/python-sdk/compare/v0.17.0...HEAD
[0.17.0]: https://github.com/nopaque/python-sdk/releases/tag/v0.17.0
[0.16.0]: https://github.com/nopaque/python-sdk/releases/tag/v0.16.0
[0.15.0]: https://github.com/nopaque/python-sdk/releases/tag/v0.15.0
[0.14.0]: https://github.com/nopaque/python-sdk/releases/tag/v0.14.0
[0.13.0]: https://github.com/nopaque/python-sdk/releases/tag/v0.13.0
[0.12.0]: https://github.com/nopaque/python-sdk/releases/tag/v0.12.0
[0.11.0]: https://github.com/nopaque/python-sdk/releases/tag/v0.11.0
[0.10.0]: https://github.com/nopaque/python-sdk/releases/tag/v0.10.0
[0.9.1]: https://github.com/nopaque/python-sdk/releases/tag/v0.9.1
[0.9.0]: https://github.com/nopaque/python-sdk/releases/tag/v0.9.0
[0.8.0]: https://github.com/nopaque/python-sdk/releases/tag/v0.8.0
[0.4.0]: https://github.com/nopaque/python-sdk/releases/tag/v0.4.0
[0.3.0]: https://github.com/nopaque/python-sdk/releases/tag/v0.3.0
[0.1.3]: https://github.com/nopaque/python-sdk/releases/tag/v0.1.3
[0.1.2]: https://github.com/nopaque/python-sdk/releases/tag/v0.1.2
[0.1.1]: https://github.com/nopaque/python-sdk/releases/tag/v0.1.1
[0.1.0]: https://github.com/nopaque/python-sdk/releases/tag/v0.1.0
