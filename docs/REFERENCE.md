# PowerSpawn reference

Everything the [README](../README.md) leaves out: every tool's arguments, configuration,
files and troubleshooting. Agents: [AGENTS.md](../AGENTS.md) is the short version.

## Tools

### spawn_claude
```json
{
  "prompt": "Your task description",
  "model": "sonnet",        // haiku | sonnet | opus | fable (or opus-5.5, sonnet-5.5, haiku-5.5, fable-5.2, …)
  "timeout": 0,             // seconds; default 0 = no limit (see Timeouts)
  "working_dir": "C:/dev/_wt/task-1"   // optional; default: the workspace
}
```

### spawn_codex
Spawn a Codex CLI agent. Models follow the GPT‑6 Astra / Sol / Terra / Luna family
(see `~/.codex/models_cache.json` / the Codex models page).
```json
{
  "prompt": "Your task description",
  "model": "sol",  // optional; omit it to use your Codex account's default
  "timeout": 0,    // seconds; default 0 = no limit (see Timeouts)
  "working_dir": "C:/dev/_wt/task-1"   // optional; default: the workspace
}
```

Without `model`, PowerSpawn passes no `--model` and Codex picks the default for your
account and CLI version, so a model OpenAI withdraws for your plan can't break
spawning. The registry default (used by the `codex` alias) is `gpt-6.2-sol`.

**Codex GPT‑6 family (December 2026, the Codex model picker):**
| Alias | Resolves to | Role |
|-------|-------------|------|
| `astra` / `gpt-6.3-astra` | `gpt-6.3-astra` | Flagship (11 Dec 2026): demanding, long-horizon work; needs Codex CLI ≥ 0.177.1 |
| `sol` / `gpt-6.2-sol` | `gpt-6.2-sol` | Everyday coding and writing |
| `terra` / `gpt-6.1-terra` | `gpt-6.1-terra` | Between Sol and Luna (Codex CLI ≥ 0.159) |
| `luna` / `gpt-6-luna` | `gpt-6-luna` | Fast, focused, repeatable tasks |

Also accepted by full id: `gpt-6.2-astra`, `gpt-6.1-sol`, `gpt-6-astra`, `gpt-6-sol`, and the
GPT‑5.6 ids (`gpt-5.6-sol`, `gpt-5.6-terra`, `gpt-5.6-luna`), which Codex took out of its picker on
2 Dec 2026 and switches away from on 23 Dec. `gpt-5.5` works only with an API-key Codex session.
`codex` → `gpt-6.2-sol`, `codex-mini` → Luna. Retired `gpt-5.4*` / `gpt-5.3-codex*` / older ids were removed.

### spawn_copilot
```json
{
  "prompt": "Your task description",
  "model": "claude-opus-5.5",
  "timeout": 0,    // seconds; default 0 = no limit (see Timeouts)
  "working_dir": "C:/dev/_wt/task-1"   // optional; default: the workspace
}
```

**Copilot models (examples):** `claude-opus-5.5` (default), `claude-sonnet-5.5`, `claude-fable-5.2`,
`claude-haiku-5.5`, `gpt-6.3-astra`, `gpt-6.2-sol`, `gpt-6.1-terra`, `gemini-4-carbon`, `gemini-4-hydrogen`,
`grok-4.7`, `auto`, … Copilot retired Claude Fable 5, Claude Haiku 4.5, Gemini 3.8 Flash, Gemini 4 Argon,
Grok 4.6 and Kimi K3 on 14 Dec 2026, so those ids are gone from the registry. Fable 5.2 needs a
Pro+, Max, Business or Enterprise plan (Business/Enterprise admins enable its policy).

### spawn_gemini_cli
Gemini CLI agent (needs `gemini` on PATH). Since 18 June 2026 Google serves Gemini CLI only with a
paid Gemini API key or an Enterprise/Standard Code Assist licence; consumer Google sign-ins moved
to Antigravity CLI, which PowerSpawn does not drive yet. Models: `gemini-4-carbon` (`gemini-4`),
`gemini-4-neon`, `gemini-4-hydrogen`, the Gemini 3.x ids, or the CLI's own default.
```json
{ "prompt": "…", "model": "…", "working_dir": "…", "yolo": false }
```
`yolo: true` auto-approves every action.

### spawn_cursor
Cursor agent CLI (needs `cursor-agent` on PATH and `CURSOR_API_KEY`). `model="auto"` works on the Free plan.
```json
{ "prompt": "…", "model": "auto", "working_dir": "…", "force": false }
```
`force: true` applies file changes directly.

### spawn_opencode
OpenCode, headless, on free models (`deepseek` = DeepSeek V4.1 Flash, the default; `glm` = GLM 5.3 Flash)
or any OpenCode `provider/model` id. Always reports to the Agent Board, and its agent also gets the
board tools for live checklist steps and notes.
```json
{ "prompt": "…", "model": "glm", "task_summary": "Card title", "board": "Billing sprint", "working_dir": "…" }
```

### spawn_grok
Spawn a Grok CLI agent (Grok Build) in headless single-turn mode. Requires
`grok` on PATH and a `grok login` session (grok.com account) — no API key.
```json
{
  "prompt": "Your task description",
  "model": "grok-4.7",           // default; also grok-4.6, grok-4.5 (see `grok models`)
  "force": true,                // default: auto-approve tools, edits applied; false = plan mode
  "timeout": 0,                 // seconds; default 0 = no limit
  "working_dir": "C:/dev/_wt/task-1",  // optional; default: the workspace
  "system_prompt": "Optional extra rules (appended via --rules)"
}
```
**Notes:** The prompt is passed via `--prompt-file`, so long spec prompts do
not hit the Windows ~8 KB command-line limit. Default model is **`grok-4.7`**, xAI's newest;
pass `grok-4.6` if an older CLI doesn't list 4.7 in `grok models`. Legacy aliases (`build`,
`composer`, `composer-2.5`, `cursor`, …) resolve to the default.

### spawn_grok_api
Legacy Grok via X.ai API (text response only). Needs `XAI_API_KEY`.
```json
{
  "prompt": "Your task description",
  "model": "grok-4.7",           // default; also grok-4.6, grok-4.5, grok-4.3, grok-4.20*
  "system_prompt": "Optional role context"
}
```
**Note:** API agent - returns text only, cannot modify files.

### spawn_gemini
Spawn a Gemini sub-agent via Google API (text response only).
```json
{
  "prompt": "Your task description",
  "model": "gemini-4-carbon"  // default; gemini-4-neon | gemini-4-hydrogen (gemini-flash) | gemini-flash-lite (3.5)
}
```
Gemini 4 Argon was retired on 15 Dec 2026; `argon` / `gemini-4-argon` now resolve to Carbon,
the model Google reroutes it to. `gemini-pro` also means Carbon.

**Note:** API agent - returns text only, cannot modify files.

### spawn_mistral
Spawn a Mistral sub-agent via Mistral API (text response only).
```json
{
  "prompt": "Your task description",
  "model": "mistral-large"     // mistral-large | mistral-large-4 | mistral-medium | mistral-small | codestral
}
```
**Note:** API agent - returns text only, cannot modify files.

### Approval prompts and sandboxes

Most CLI workers start with approval prompts off, because nobody is there to answer them.

| Worker | Started with | To change it |
|---|---|---|
| Claude | `--dangerously-skip-permissions` | `dangerously_skip_permissions=false` on `spawn_claude` |
| Codex | `--dangerously-bypass-approvals-and-sandbox` | no option yet |
| Copilot | `--allow-all-tools --allow-all-paths` | no option yet |
| Grok | `--always-approve` | `force=false` on `spawn_grok`: it plans and changes nothing |
| OpenCode | `--auto` | no option yet |
| Cursor, Gemini CLI | no automatic approval | `force=true` / `yolo=true` turns it on |
| API agents (Gemini, Grok, Mistral) | text only: they can't touch your files | |

With prompts off, a worker can edit files, run commands and use the network with your user's
rights. A worktree keeps its work apart but does not lock it in; use a container or VM for that.

### Every spawn_* also takes
```json
{
  "name": "auth-fix",       // optional unique agent name (default: <cli>-<4 hex>)
  "channel": "release",     // optional PowerChannel channel, or "dedicated" for dm-<name>
                            // (Claude, Codex, Copilot, Cursor, Gemini CLI, OpenCode only)
  "board": "Billing sprint",// optional Agent Board id or title: report start and finish there
  "board_port": 41777,      // optional: 41777 PowerScroll notebook, 41778 standalone PowerBoard
  "board_card": 2,          // optional: take over this kicked-off card instead of making one
  "plan": "/abs/PLAN.md",   // optional: the worker's plan (it gets a plan brief)
  "plan_iteration": "v0.12.1", // optional; default: the plan's current iteration
  "plan_task": 2,           // optional: 1-based task index or its text; ticked when the worker succeeds
  "timeout": 0              // optional seconds; 0 = no limit
}
```
See [docs/powerchannel.md](https://github.com/CynaCons/powerspawn/blob/main/docs/powerchannel.md).

### Effort

`effort` on any `spawn_*` or `resume` sets the reasoning effort level. Without it the call to the
CLI or API is the same as before, so the provider's (or your CLI config's) default applies.

| Provider | Passed as | Levels in `models.json` | Models with their own list |
|---|---|---|---|
| claude | `--effort X` | low, medium, high, xhigh, max | Opus 4.6, Sonnet 4.6: no xhigh. Haiku 4.5: none |
| codex | `-c model_reasoning_effort='X'` (before `resume`) | low to max, ultra, persistent | persistent only on gpt-6.3-astra; luna: up to max; gpt-5.5: up to xhigh |
| copilot | `--reasoning-effort X` | none, minimal, low to max | none listed: which model takes which level is not documented |
| grok | `--reasoning-effort X` | low to xhigh | grok-4.5: low to high |
| opencode | `-m provider/model#X` | none, minimal, low to max | none listed: variants depend on the model, OpenCode rejects unknown ones |
| cursor | another model name | low to max | only `gemini-4-argon-high` (high) |
| gemini-cli | `thinkingLevel` in the project settings | minimal to xhigh | as gemini below |
| gemini | `ThinkingConfig(thinking_level=X)` | minimal to xhigh | 4 Carbon, 3.8 Flash, 3.1 Pro: low to high; 4 Neon, 4 Hydrogen: low to xhigh; 3.6 Flash, Flash-Lite: minimal to high |
| grok-api | `reasoning_effort` in the request body | none, low to xhigh | 4.7, 4.6: low to xhigh; 4.5: low to high; 4.3: none, low, medium; 4.20 non-reasoning: none |
| mistral | `completion_args.reasoning_effort` | none, low, medium, high, max | Small 4: none, high; Large 4: low, medium, high; GLM 5.3: low, high, max |

- A model not listed (and any id that is not in the registry) takes every level of its provider;
  the CLI or API has the last word. So does `codex` without `model`, which runs your account's
  own default.
- An unsupported level returns `error_type: "EffortError"` naming the model and its levels.
  Nothing is started.
- Change the lists in your own `models.json`; a model's list replaces the packaged one, an empty
  list means no effort:

```json
{ "claude": { "effort": { "models": { "claude-opus-5-6": ["low", "medium", "high"] } } } }
```

- **Cursor** has no flag. A model takes effort only if `models.json` maps levels to model names:
  `{ "cursor": { "effort": { "models": { "my-model": { "high": "my-model-high" } } } } }`.
  Or pass the model name that contains the level as `model`.
- **Gemini CLI** has no flag. PowerSpawn adds a model config alias with `thinkingLevel` to
  `<working_dir>/.gemini/settings.json` for the run, then removes it (a file it created is
  deleted). The CLI reads that file only in a trusted folder, and does not run headless in an
  untrusted one. Refused: `working_dir` is your home folder, the file is not plain JSON (comments),
  or another agent in the same folder runs the same model at another level. While the run lasts,
  other Gemini CLI runs of that model in the folder get the level too, and the file shows up in
  `git status`. A temporary file in `GEMINI_CLI_SYSTEM_SETTINGS_PATH` is not used: the CLI skips
  system files that root does not own.
- **Resume** keeps the effort; `effort` on `resume` replaces it. If you change `model` and the new
  one can't take the kept level, it is dropped and the response has a `warning`.
- `spawn_*` responses, `list`, `result` and IAC.md show the effort when one was asked for.

Not confirmed on a signed-in machine: see [TODO.md](../TODO.md).

### resume
```json
{
  "agent_id": "3f9a01bc",   // from spawn_*, or the agent's name
  "prompt": "Next message; the agent remembers the earlier turns",
  "timeout": 0,             // optional; default as for spawn_*
  "model": "sonnet",        // optional; default: the agent's model
  "effort": "high",         // optional; default: the agent's effort (see Effort)
  "channel": "release"      // optional; default: the agent's channel ("none" for none)
}
```
Continues a finished agent's conversation (see [Resumable agents](../README.md#resumable-agents)). Returns at
once with the same `agent_id`; collect with `result`.

### terminate_agent
```json
{
  "agent_id": "3f9a01bc",   // a running agent's id or name, or "all"
  "reason": "budget spent"  // optional; recorded as the result's error
}
```
Kills the agent's CLI process tree at once and records the turn as failed with
`status: "terminated"` (its Agent Board card closes as failed). Returns the stopped agents with
how many processes were killed. An API agent has no process: its call finishes in the background
and its late result is dropped. A CLI agent with a saved session can be `resume`d afterwards.
Refused (`NotRunning`) when the agent is not running.

Several agents in one call: pass `"agent_ids": ["3f9a01bc", "codex-tests"]` (ids or names)
instead. Stops those that run and lists the others in `not_running`; never refused.

### kickoff_plan
Put one iteration of a PowerPlan plan on an Agent Board: one card per task.
```json
{
  "plan": "plans/pln_editor.md",   // pln_*.md or PLAN.md
  "plan_iteration": "v0.12.1",     // optional; default: the current iteration
  "board": "Safe writes",          // optional board id or title; default: the first board
  "board_port": 41777,             // optional, as on spawn_*
  "dry_run": true                  // optional: show the cards without creating them
}
```
Cards get the iteration version, the task's work package (`[TAG]` title prefix) and `plan` as
labels, subtasks as the checklist, and the task's `[agent: x]` (else the plan's `**Agent:**`) as
assignee. Ticked tasks land in Done; `Owner request …` tasks wait on the owner. Safe to repeat:
only missing cards are added. The result lists a ready `spawn_*` call per To do card.

### sync_plan
```json
{ "plan": "PLAN.md", "plan_iteration": "v0.12.1", "board": "…", "board_port": 41777 }
```
Reconciles plan and board: cards in Done tick their tasks, ticked tasks move their cards to Done.
Plan writes go through powerplan's locked writes (`powerspawn[plan]`).

### list
Returns running agents (id, seconds, type, name, channel), the last completed ones and the most
recent resumable agents.

### result
```json
{
  "agent_id": "abc123"
}
```
Returns the agent's output, cost, status, name and channel, plus `session_id`, `resumable`
and `turn` (1 for the first run, 2 after the first resume, ...).

Several agents in one call: pass `"agent_ids": ["abc123", "def456"]` (up to 50) instead.
Returns `{results, counts}`: one entry per id (finished, `running` or `not_found`) and how many
are in each status.

### wait_for_agents
Blocks until all running agents complete. Returns all results.

### verify_providers_availability
Reports which `spawn_*` tools can run on this machine: CLI providers are checked on
PATH, API providers by API key. Missing ones come with a hint and an install link.
CLI logins aren't checked; a missing login shows up when you spawn.

## Configuration

CLI agents use the logins of the CLIs you already have (`claude`, `codex`, `copilot`, …):
PowerSpawn needs no key for them. API agents need keys (below).

| What | Where |
|------|-------|
| API keys | `XAI_API_KEY`, `GEMINI_API_KEY`, `MISTRAL_API_KEY` in the client's `env` block (preferred), or an `api_keys.json` in `<project>/.powerspawn/` or the user config dir (`%APPDATA%\powerspawn\` / `~/.config/powerspawn/`) |
| Extra/changed models | A `models.json` in the same places. It only needs the providers and aliases you change; they're layered on top of the bundled registry. |
| Workspace | Defaults to the client's working directory; set `POWERSPAWN_WORKSPACE` to override |
| IAC.md log | `<project>/.powerspawn/IAC.md` (override with `POWERSPAWN_STATE_DIR`) |

### Timeouts

CLI spawns (`spawn_claude`, `spawn_codex`, `spawn_copilot`, `spawn_cursor`, `spawn_gemini_cli`,
`spawn_opencode`, `spawn_grok`) have **no time limit by default**: a worker runs until its CLI
exits. To have PowerSpawn kill a run's whole process tree after a while:

- pass `timeout` (seconds) on the spawn, or
- set `POWERSPAWN_TIMEOUT` (seconds) to give every spawn that passes no `timeout` a limit.

`timeout: 0` (or `POWERSPAWN_TIMEOUT=0` / `off`) means no limit. A per-spawn `timeout` wins over
the environment. The tradeoff: with no limit, a CLI that wedges (it happens on Windows, see
`proc.py`) keeps its worker running until you stop it, so set a limit for unattended batches.

### API Provider Keys

For API agents (Grok, Gemini, Mistral), configure keys via:

1. **Local file** (takes priority): Create `api_keys.json`:
   ```json
   {
     "XAI_API_KEY": "your-grok-key",
     "GEMINI_API_KEY": "your-gemini-key",
     "MISTRAL_API_KEY": "your-mistral-key"
   }
   ```

2. **Environment variables**: Set `XAI_API_KEY`, `GEMINI_API_KEY`, `MISTRAL_API_KEY`

Aliases supported: `GROK_API_KEY`, `GOOGLE_API_KEY` also work.

Get keys from:
- Grok: https://console.x.ai
- Gemini: https://aistudio.google.com/apikey
- Mistral: https://console.mistral.ai

## Files

```
powerspawn/                 # the repo root is the Python package
├── mcp_server.py           # MCP server: tool schemas and dispatch
├── agent_manager.py        # running / completed agents, wait_for_agents
├── providers/              # one module per CLI or API (claude, codex, copilot, cursor,
│                           #   gemini_cli, grok, opencode, gemini, grok_api, mistral)
│   └── powerboard.py       # Agent Board start/finish reporting
├── channel.py              # PowerChannel wiring for spawn_*(channel=…)
├── sessions.py             # resume(): saved sessions in .powerspawn/sessions.json
├── context.py              # injects the project's AGENTS.md into workers that don't load it
├── logger.py               # IAC.md: active agents + audit trail, file-locked
├── proc.py                 # process trees, timeouts, Windows quirks
├── config.py, paths.py     # settings, model registry (models.json), state dirs
├── site/                   # powerspawn.com
└── tests/                  # pytest -q
```

## Your project's briefing files

Every worker gets your project's **AGENTS.md** as its briefing: CLIs that load it themselves
(Codex, Copilot, …) read it from the project root, and PowerSpawn prepends it to the prompt for
the others (`context.py`; `POWERSPAWN_NO_AGENTS_CONTEXT=1` turns that off). Claude Code also
loads **CLAUDE.md**. Put in them what every worker should know: structure, key files, how to
test, what not to touch.

### IAC.md - Inter Agent Context
Contains active agents status at the top, followed by interaction history. The coordinator writes task assignments here. Agents read instructions and append results. Format:

```markdown
## Task: Run Production Tests
**Assigned to:** Codex
**Status:** In Progress
**Timestamp:** 2025-12-01T20:30:00

### Instructions
Run `npm run test:production` and report any failures...

### Result
[Agent appends result here when complete]
```

## Troubleshooting

### Copilot "Permission denied" for file writes

**Symptom:** Copilot agent reports "Permission denied and could not request permission from user" when trying to create or edit files.

**Cause:** The `--allow-tool` flag in Copilot CLI takes a **variadic argument list**, meaning multiple tools must be passed as arguments to a single flag.

**Wrong:**
```bash
copilot --allow-tool shell --allow-tool write  # Each flag only gets one arg
```

**Correct:**
```bash
copilot --allow-tool shell write  # Both tools as args to one flag
```

**Fix in code:**
```python
# Wrong - separate flags
cmd = ["--allow-tool", "shell", "--allow-tool", "write"]

# Correct - single flag with multiple args
cmd = ["--allow-tool", "shell", "write"]
```

Fixed in PowerSpawn v1.6.2.

---

## Why PowerSpawn?

### 1. Uses Your Existing CLI Subscriptions
PowerSpawn spawns **real CLI agents** (Claude Code, GitHub Copilot, Codex) that you already have installed. No API keys to manage separately - just use your existing subscriptions.

### 2. Deterministic, Not Hopeful
The MCP server **wraps** sub-agents and handles all logging deterministically. We don't rely on agents "following instructions" to update files - the orchestrator captures inputs/outputs automatically.

### 3. Distribute Load Across Subscriptions
Hit Claude's rate limit? Spawn a Codex agent instead. PowerSpawn lets you **balance work across multiple AI subscriptions**, maximizing your throughput.

### 4. Full Oversight for User and Coordinator
- **IAC.md** - Inter Agent Context: Active agents table at top + complete audit trail of all inputs and outputs (newest first, last 15 entries)

### 5. Persistent Memory Across Sessions
File-based state means **sessions can resume** even after:
- Coordinator agent runs out of context window
- Process restarts or crashes
- Hours or days between work sessions

### 6. Parallel Work in the Same Project
Multiple agents can work on different tasks simultaneously. The file-based architecture prevents conflicts and provides clear separation.

### 7. Extend Your Context Window
Sub-agents do the heavy lifting — reading files, searching code, running tests — and return **concise summaries** instead of raw data. Your coordinator's context stays lean, enabling:
- **Longer sessions** before hitting context limits
- **More complex tasks** within model constraints
- **Better focus** on orchestration, not file contents

## Comparison with Other Frameworks

| Feature | PowerSpawn | AutoGen | CrewAI | LangGraph |
|---------|------------|---------|--------|-----------|
| Cross-model spawning | **Yes** (Claude, Codex, Copilot, Gemini, Cursor, Grok, OpenCode) | No | No | No |
| Model diversity | **GPT, Claude, Gemini, Grok, Mistral, open models** | Limited | Limited | Limited |
| Uses existing CLI subscriptions | **Yes** | No | No | No |
| Deterministic logging | **Yes** | No | No | No |
| File-based persistence | **Yes** (IAC.md) | No | No | No |
| Context window optimization | **Yes** (summaries) | No | No | No |
| Zero infrastructure | **Yes** | Partial | Partial | No |
| MCP protocol native | **Yes** | No | No | No |

## The IAC Pattern (Inter Agent Context)

Traditional multi-agent systems use in-memory message passing or databases. PowerSpawn uses a single **markdown file** (IAC.md) as both status tracker and communication channel:

```
┌─────────────────────────────────────────────────────────────────┐
│                    COORDINATOR (Claude/Copilot)                 │
│                    Reads IAC.md, writes tasks                   │
└───────────────────────────┬─────────────────────────────────────┘
                            │
                            ▼
              ┌─────────────────────────────┐
              │         IAC.md              │
              │  • Task assignments         │
              │  • Agent results            │
              │  • Human-readable log       │
              │  • Git-trackable            │
              └─────────────────────────────┘
                            │
        ┌───────────────────┼───────────────────┐
        ▼                   ▼                   ▼
┌─────────────────┐ ┌─────────────────┐ ┌─────────────────┐
│ CODEX SUB-AGENT │ │ CLAUDE SUB-AGENT│ │COPILOT SUB-AGENT│
│ • GPT-6 family  │ │ • Claude models │ │ • GPT/Claude/   │
│ • Reads AGENTS  │ │ • Reads CLAUDE  │ │   Gemini models │
│ • Writes IAC.md │ │ • Writes IAC.md │ │ • Reads AGENTS  │
└─────────────────┘ └─────────────────┘ └─────────────────┘
```

**Why this matters:**
- **Auditable**: Every agent interaction is logged in plain markdown
- **Debuggable**: Read IAC.md to see exactly what happened
- **Persistent**: Survives process restarts, session timeouts
- **Version-controllable**: Git tracks your agent history

## Novelty Research (December 2025)

We analyzed 900+ MCP repositories and major frameworks. Findings:

| Claim | Verified | Evidence |
|-------|----------|----------|
| IAC.md pattern is novel | **Yes** | No equivalent found in existing repos |
| Cross-model orchestration is rare | **Yes** | Only 19 repos mention Claude + Codex together |
| MCP for agent spawning is uncommon | **Yes** | Most MCP servers are for external tools |

**Closest competitor**: `claude-flow` (1k stars) - but Claude-only, no cross-model support.
