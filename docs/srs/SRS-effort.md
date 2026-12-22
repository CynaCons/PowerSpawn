# Effort level per agent

| ID | Requirement | Type | Source | Priority | Verification criterion | Method | Status | Evidence |
|---|---|---|---|---|---|---|---|---|
| SRS-EFF-001 | Every `spawn_*` tool shall accept an optional `effort`. | interface | INT-ead118 | must | The schema of all 10 spawn tools has `effort`, and none requires it | Test | agreed | passed: test_srs_eff_001_every_spawn_tool_takes_effort |
| SRS-EFF-002 | An agent spawned without `effort` shall start with the same command line or API request as before this feature. | functional | INT-ead118 | must | For each provider the captured call without effort contains no effort setting | Test | agreed | passed: test_srs_eff_002_no_effort_leaves_the_call_as_before[claude] (+9) |
| SRS-EFF-003 | Each provider shall hand the requested level to its CLI or API in the form that provider documents. | functional | INT-ead118 | must | For each provider the captured call holds the documented flag, setting, model variant or field with the level | Test | agreed | passed: test_srs_eff_003_provider_gets_the_documented_form[claude] (+19) |
| SRS-EFF-004 | A level the chosen model does not support shall be refused before an agent starts. | functional | INT-ead118 | must | The call returns an error that names the model and its supported levels, and no process is started | Test | agreed | passed: test_srs_eff_004_unsupported_level_starts_nothing[claude-haiku-4.5-low-claude-haiku-4-5-none] (+6) |
| SRS-EFF-005 | A model that is not in the registry shall accept every level its provider knows. | functional | INT-ead118 | should | An unknown Codex model id starts with `high` and is refused with `banana` | Test | agreed | passed: test_srs_eff_005_unknown_model_takes_the_provider_levels |
| SRS-EFF-006 | A resumed agent shall keep its effort unless the resume call gives another. | functional | INT-ead118 | must | A resume without effort reuses the first level, one with effort uses the new level | Test | agreed | passed: test_srs_eff_006_resume_keeps_or_overrides |
| SRS-EFF-007 | A resume with another model shall drop a kept effort that the new model does not support and say so. | functional | INT-ead118 | should | The resume starts without effort and the response has a warning naming the dropped level | Test | agreed | passed: test_srs_eff_007_model_change_drops_a_level_it_cannot_take |
| SRS-EFF-008 | The supported levels shall come from `models.json` and follow a user's override of that file. | interface | INT-ead118 | should | A workspace `models.json` that changes one model's levels changes what is accepted | Test | agreed | passed: test_srs_eff_008_workspace_models_json_changes_what_is_accepted |
| SRS-EFF-009 | The effort of an agent shall be visible in the spawn response, in `list` and in `result`. | functional | INT-ead118 | should | All three outputs of an agent spawned with `high` contain `high` | Test | agreed | passed: test_srs_eff_009_effort_is_visible |

## Analysis

- **Consistent:** 002 and 006 don't conflict: a resume keeps a level only when the agent had one.
- **Feasible:** seven providers document a flag, a setting or an API field. Cursor
  has no flag, only model names that contain the level. Gemini CLI takes it from a
  settings file. Neither could be tried on a signed-in machine.
- **Affects:** the tool schemas of all agents, the session store (one more saved
  option) and the site's agent picker, which reads `models.json`.
