# PowerSpawn Plan

**Project:** PowerSpawn, one MCP server that spawns CLI and API coding agents.
**Released:** GitHub Releases on merge to main (`publish.yml` tags `v<__version__>`).
PyPI and the MCP Registry wait on the PyPI trusted publisher (see Open items).

Newest iteration first. Earlier history (v1.5 to v1.11) is in git and in the
changelog at the top of `mcp_server.py`.

---

## v1.20 — Effort level per agent

### v1.20.2 — A title that says what it does
**Goal:** Owner request 2026-12-31: the tool names drown in gaming results when people search. The name stays; every title now says what the tool does, and the family is called "Power Tools for AI agents".
- [x] "PowerSpawn: run AI coding agents from one place" on the site, in the README and as the MCP Registry title [agent: claude-opus-5-6]
- [x] "Power Tools for AI agents" in the family bar, section, footer and diagram (`site/family/`, same copy in all nine repos) [agent: claude-opus-5-6]
- [x] Release v1.20.2; no change to how the tool works [agent: claude-opus-5-6]

### v1.20.1 — Say that workers don't ask
**Goal:** Blocker from the 2026-12-31 readiness assessment, which the owner asked to fix and release: most CLI workers start with approval prompts off, and neither the README nor the site said so. The defaults stay as they are.
- [x] README section before the examples, REFERENCE, AGENTS and the site FAQ, with a table per worker [agent: claude-opus-5-6]
- [x] tests/test_mcp_server.py: the table's flags are the ones the providers pass; the server reports the package version (it said 1.19.0) [agent: claude-opus-5-6]

### v1.20.0 — `effort` on every spawn
**Goal:** Owner request 2026-12-22: choose the reasoning effort of each agent, for every supported model. First feature built with PowerFlow 0.4 (requirements in docs/srs/SRS-effort.md).
- [x] `effort` on all ten `spawn_*` tools and `resume`, checked before the agent starts [agent: claude-sonnet-5-6]
- [x] Levels per provider and model in models.json; Claude Opus 5.6 and Sonnet 5.6 aliases [agent: claude-sonnet-5-6]
- [x] tests/test_effort.py (44 tests), README, REFERENCE, AGENTS [agent: claude-sonnet-5-6]
- [ ] Confirm the levels on a signed-in machine (TODO.md lists them)
- [ ] Gemini CLI skips settings files that root does not own, so `channel` on spawn_gemini_cli is probably broken: check and move it to the project settings

## v1.19 — Fewer round trips

### v1.19.0 — Batch result and terminate
**Goal:** Owner request 2026-12-18: "evaluate all our Powertools and look for examples where we can batch operations in our bridges and MCPs." A coordinator watching ten agents should not pay ten `result` calls.
- [x] `result` takes `agent_ids` (up to 50), returns `{results, counts}` [agent: claude-opus-5-5]
- [x] `terminate_agent` takes `agent_ids` (ids or names), reports `not_running` [agent: claude-opus-5-5]
- [x] tests/test_batch.py, docs [agent: claude-opus-5-5]

## v1.18 — Model refresh, December 2026

### v1.18.0 — GPT-6.3 Astra, Fable 5.2, Gemini 4, Grok 4.7
**Goal:** Owner request 2026-12-16: support the latest models (GPT-6.3 Astra and friends) and bring every doc up to date.
- [x] Codex: `astra` = GPT-6.3 Astra (11 Dec), `sol` = GPT-6.2 Sol (registry default), `terra` = GPT-6.1 Terra, GPT-6.2 Astra by full id
- [x] Claude: `fable-5.2`; Copilot and Cursor: Claude Fable 5.2, Haiku 5.5, GPT-6.3 Astra, GPT-6.2 Sol, Gemini 4 Carbon / Hydrogen
- [x] Copilot: models GitHub retired on 14 Dec removed (Fable 5, Haiku 4.5, Gemini 3.8 Flash, Gemini 4 Argon, Grok 4.6, Kimi K3)
- [x] Gemini API: default Gemini 4 Carbon; Neon and Hydrogen added; Argon (retired 15 Dec) resolves to Carbon
- [x] Gemini CLI: Gemini 4 ids; docs say it now needs a Gemini API key (consumer sign-in moved to Antigravity CLI)
- [x] Grok CLI default grok-4.7; Grok API `grok-build` (grok-build-0.1, ended 19 Nov) removed
- [x] Tests, tool descriptions, README, docs/REFERENCE.md, site, PLAN/TODO/design docs refreshed
- [ ] Confirm the new ids on a signed-in machine (TODO.md lists them)

### v1.18.1 — Gemini CLI follows the Argon retirement
**Goal:** Coherence pass 2026-12-16: the Gemini CLI provider routes retired Argon ids the same way as the Gemini API.
- [x] Gemini CLI: `argon` / `gemini-4-argon` resolve to `gemini-4-carbon`; test added

## v1.17 — terminate_agent

### v1.17.0 — Stop a worker
- [x] `terminate_agent(agent_id | name | "all")` kills a worker's process tree; resumable later

### v1.17.1 — Terminate wins the race
- [x] The agent is recorded as terminated before the kill, so its own result can't win the race

## v1.16 — PowerPlan link
> A plan written in PowerPlan becomes board cards, the agents that work them are told their plan, and the plan reflects the board.

### v1.16.0 — kickoff_plan, sync_plan, spawn plan args
- [x] `kickoff_plan`, `sync_plan`, and `plan` / `plan_iteration` / `plan_task` / `board_card` on every spawn

### v1.16.1 — Match PowerScroll plan-page cards by file name
- [x] Cards kicked off from a PowerScroll plan page match by file name

### v1.16.2 — PowerBoard tarball, new docs
- [x] Board reporting to a standalone PowerBoard (port 41778) uses PowerBoard's release tarball; new README, REFERENCE and AGENTS.md

## v1.15 — Resumable agents

### v1.15.0 — resume for every provider
- [x] `resume(agent_id_or_name, prompt)` for every provider (CLI session ids, API agents replay their last 20 turns)
- [x] `publish.yml` releases on merge to main

## v1.14 — Agent Board reporting

### v1.14.0 — Every agent reports to the Agent Board
- [x] `board` and `board_port` on every spawn (41777 PowerScroll Agent Board, 41778 PowerBoard)
- [x] Start card in **doing**, finish note, done or waiting

## v1.13 — No spawn time limit

### v1.13.0 — No spawn time limit by default
- [x] CLI spawns default to no timeout; `POWERSPAWN_TIMEOUT` sets one
- [x] `spawn_grok` defaults to `force=true` and judges success from the CLI's JSON result

## v1.12 — PowerChannel integration

### v1.12.0 — Spawn workers into PowerChannel channels
- [x] Unique worker names, optional `channel` (feature or dedicated), PowerChannel MCP injected per run
- [x] Lifecycle posts, channel traffic mirrored into IAC.md, docs/powerchannel.md

## Site — powerspawn.com
- [x] 2026-12-13: static HTML on the shared Power tools design system (`site/family/`)
- [x] 2026-12-15: release chip, worker lifecycle, IAC.md excerpt, agent picker fed by `models.json`, install tabs, FAQ

---

## Open items
- [ ] PyPI + MCP Registry: owner adds the PyPI pending trusted publisher (project `powerspawn`, owner CynaCons, repo PowerSpawn, workflow `publish.yml`, environment `pypi`), then sets repo variable `PUBLISH_PYPI=true`
- [ ] Antigravity CLI provider (Google's replacement for Gemini CLI for consumer accounts)

## Backlog
- [ ] Phase 3: a watcher resumes a sleeping worker when its dedicated channel gets a message
- [ ] Grok channel support through grok agent stdio and `--plugin-dir`
- [ ] Measure Copilot and OpenCode MCP tool-call limits for channel waits
- [ ] Advisor panel (docs/advisor-panel-spec.md, draft, not built)
