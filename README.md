<!-- mcp-name: io.github.CynaCons/powerspawn -->
# PowerSpawn - Universal Multi-Agent MCP Server

**Live:** [powerspawn.com](https://powerspawn.com) | **Version 1.9.0**

> **Spawn Claude, Codex, AND Copilot from one coordinator. Your agents leave a paper trail.**

A lightweight MCP server for cross-model AI agent orchestration. Works with Claude Code, GitHub Copilot, and any MCP-compatible client. Supports GPT, Claude, Gemini, Grok, and Mistral models through CLI and API providers.

### Companion: [powerplan](https://github.com/CynaCons/powerplan)

[powerplan](https://github.com/CynaCons/powerplan) is a **separate MCP server** that
makes `PLAN.md` the operational backbone of agentic work (show progress, manage
iterations/tasks). It is published as `powerplan-mcp`; register it next to PowerSpawn:

```json
{
  "mcpServers": {
    "powerspawn": { "command": "uvx", "args": ["powerspawn"] },
    "powerplan":  { "command": "uvx", "args": ["powerplan-mcp"] }
  }
}
```

This repo also vendors powerplan as a git submodule (`powerplan/`) for development.

Site / docs: [cynacons.github.io/powerplan](https://cynacons.github.io/powerplan/)

---

## Two Modes of Operation

PowerSpawn offers two distinct ways to spawn agents, each with different capabilities:

### CLI Agents (Full Autonomy)

| Provider | Command | Can Edit Files | Can Run Commands | Best For |
|----------|---------|----------------|------------------|----------|
| **Claude** | `spawn_claude` | ✓ Yes | ✓ Yes | Complex reasoning, code review |
| **Codex** | `spawn_codex` | ✓ Yes | ✓ Yes | Code generation, testing |
| **Copilot** | `spawn_copilot` | ✓ Yes | ✓ Yes | Multi-model via CLI |
| **Gemini** | `spawn_gemini_cli` | ✓ Yes | ✓ Yes | Multimodal via CLI |
| **Cursor** | `spawn_cursor` | ✓ Yes (`force`) | ✓ Yes | Cursor agent CLI (`model="auto"` on the Free plan) |
| **Grok** | `spawn_grok` | ✓ Yes (`force`) | ✓ Yes | Grok Build agent (Grok 4.6 / 4.7) |
| **OpenCode** | `spawn_opencode` | ✓ Yes | ✓ Yes | Free models (DeepSeek V4.1 Flash, GLM 5.3 Flash), live PowerBoard card |

#### OpenCode agents report to your PowerBoard

`spawn_opencode` runs `opencode run` headless (private server, permissions
auto-approved) and defaults to the free `opencode/deepseek-v4.1-flash-free`
(`model="glm"` for GLM 5.3 Flash). Dropped free-endpoint connections are retried.

When your PowerBoard is open and its Agent bridge is on, every spawn shows up
there live:

1. PowerSpawn creates a card in **doing**, claimed by the agent's name
   (`agent_name`, default `oc-<model>-<hex>`), and marks the agent active.
2. The agent gets the `powerboard` MCP server under that name and adds its plan
   as checklist steps, ticks them, and posts notes and status lines as it works.
3. On exit PowerSpawn posts the final answer as a note and moves the card to
   **done**, or to **waiting** with the error when the run failed.

PowerBoard runs in two hosts, and the same board tools work in both:

- **Standalone** — open `PowerBoard.html`, which starts the `powerboard-mcp`
  server on port 41778. This is the default: `POWERBOARD_MCP_COMMAND` falls back
  to `npx -y powerboard-mcp`.
- **Embedded in PowerScroll** — open a
  [PowerScroll](https://github.com/CynaCons/PowerScroll) notebook with a board
  and its Agent bridge on; the board is served by `powerscroll-mcp`. Point
  `POWERBOARD_MCP_COMMAND` at that server instead.

Only the configuration changes between the two hosts — the tools
(`board_list`, `card_create`, …) are identical. PowerSpawn does steps 1 and 3
itself, so the card is right even when a model ignores the board instructions.
A missing board never fails a spawn; the result says why the card was skipped.

#### Every agent can report to the Agent Board

Any `spawn_*` call (Claude, Codex, Copilot, Cursor, Gemini, Grok, OpenCode and
the API agents) takes `board` and `board_port`. Give either one and PowerSpawn
puts the worker on that Agent Board: a card in **doing**, claimed by the worker's
`name`, when it starts, and the result note plus **done** (or **waiting** with the
error) when it finishes. The card is created beside the agent, so it never delays
the start, and `result` shows the card number (`board_card`).

```text
spawn_codex(prompt="Fix the login redirect loop", name="codex-login", board_port=41777)
```

`board_port` is the Agent bridge port of the app that shows the board:

| Port | Board | Server PowerSpawn talks to |
|------|-------|----------------------------|
| `41777` | a PowerScroll notebook's Agent Board | `powerscroll-mcp` from PowerScroll's latest release (`powerscroll-mcp.tgz`) |
| `41778` | standalone PowerBoard | `powerboard-mcp` |
| other | either app with a changed bridge port | `powerboard-mcp`, with the port passed on |

Turn on the app's Agent bridge (Settings) and keep the notebook open. Set
`POWERSPAWN_BOARD_PORT` once to report every spawn without passing it each
time. `spawn_opencode` always reports and also hands its agent the board tools
for live checklist steps and notes.

| Env var | Default | Purpose |
|---------|---------|---------|
| `POWERSPAWN_BOARD_PORT` | unset | Default `board_port` for every spawn; setting it turns reporting on for all agents. |
| `POWERBOARD_MCP_COMMAND` | `npx -y powerboard-mcp` (port 41777: PowerScroll's release tarball) | Board MCP server command line (or a JSON array). Legacy alias `POWERSCROLL_MCP_COMMAND` is still read; `POWERBOARD_*` wins. |
| `POWERBOARD_BOARD` | first board | Board id or title to report to (`board` argument overrides); setting it turns reporting on for all agents. Legacy alias `POWERSCROLL_BOARD` is still read. |
| `POWERSPAWN_BOARD` | `on` | `off` disables board reporting; `all` reports every spawn, even without a board or port. |

#### From a PowerPlan plan to the board to the agents

Write and review the plan in PowerPlan (`powerplan web`), then kick it off:

```text
kickoff_plan(plan="plans/pln_editor.md", board_port=41777)              # the current iteration
kickoff_plan(plan="PLAN.md", plan_iteration="v0.12.1", board="Safe writes", dry_run=true)
```

Each task becomes one card: the iteration version, its work package (`[SAFE-01]`
in the title) and `plan` as labels, its subtasks as the checklist, and the task's
`[agent: x]` tag (else the plan's `**Agent:**`) as assignee. Ticked tasks land in
Done and `Owner request …` tasks wait on you. Kick-off is safe to repeat: each
card's description links it to its task, so only missing cards are added. The
result lists one ready `spawn_*` call per To do card:

```text
spawn_codex(name="codex-5.3", prompt="...", plan="/abs/plans/pln_editor.md",
            plan_iteration="v0.12.1", plan_task=2, board_port=41777, board_card=2)
```

That worker is told its plan, iteration, task and card, takes the card over
(claimed, Doing) instead of making a new one, and when it succeeds PowerSpawn
ticks the task in the plan itself. `sync_plan(plan=…)` reconciles at any time:
cards in Done tick their tasks, ticked tasks move their cards to Done. Plan
writes go through powerplan's locked writes (`pip install "powerspawn[plan]"`),
so they never clobber the editor or another agent.

**Use CLI agents for:**
- Code refactoring across multiple files
- Running test suites and fixing failures
- Creating new features with file creation
- Git operations and commits
- Any task requiring filesystem access

### API Agents (Text Response Only)

| Provider | Function | Can Edit Files | Can Run Commands | Best For |
|----------|----------|----------------|------------------|----------|
| **Grok** | `spawn_grok_api` | ✗ No | ✗ No | Legacy text-only fallback |
| **Gemini** | `spawn_gemini` | ✗ No | ✗ No | Long context, multimodal |
| **Mistral** | `spawn_mistral` | ✗ No | ✗ No | European AI, code tasks |

**Use API agents for:**
- Research and summarization (coordinator applies results)
- Getting a "second opinion" from different models
- Drafting text (cover letters, documentation)
- Code review analysis (coordinator applies fixes)
- Translation, brainstorming, ideation
- Parallel queries to multiple models

### Key Difference

```
CLI Agent:   Coordinator → Agent → [MODIFIES FILES] → Result
API Agent:   Coordinator → Agent → [TEXT RESPONSE] → Coordinator applies changes
```

**Example workflow with API agents:**
```
Coordinator: "Ask Gemini and Grok to review this function"
→ spawn_gemini("Review this code: ...")
→ spawn_grok("Review this code: ...")
→ Both return analysis text
→ Coordinator synthesizes feedback and applies fixes
```

## Workers on channels (PowerChannel)

Every spawn gets a unique agent name, and can join a
[PowerChannel](https://github.com/CynaCons/PowerChannel) channel where it posts results and asks
you questions while it runs. PowerSpawn keeps the worker's lifecycle and model; PowerChannel
carries the conversation. It is optional: install it with `pip install "powerspawn[channel]"`
(or `uvx --from "powerspawn[channel]" powerspawn`), and give your own app the PowerChannel MCP so
you can read and answer (`claude mcp add --scope user powerchannel -- uvx powerchannel`).

```text
spawn_codex(prompt="Fix the flaky login test ...", name="auth-fix", channel="release")
read(me="lead", channel="release", wait_seconds=600)
  → powerspawn: started auth-fix: codex (codex default). Task: Fix the flaky login test ...
  → auth-fix: @coordinator: mock the SMTP server, or mark the test as integration?
post(me="lead", channel="release", message="@auth-fix: mock it with tests/fixtures/smtp.py.")
  → auth-fix: done, test mocked on branch fix/login (commit 8d8a235)
  → powerspawn: finished auth-fix in 214s: ...
```

| Argument | Meaning |
|---|---|
| `name` (every `spawn_*`) | The worker's unique name on PowerChannel and in `list`, `result` and IAC.md. Default: `<cli>-<4 hex>`, e.g. `codex-3f9a`. |
| `channel` (Claude, Codex, Copilot, Cursor, Gemini CLI, OpenCode) | Omit: no channel. `"release"`: a shared feature channel. `"dedicated"`: a channel of its own, `dm-<name>`. |

With a channel, the worker gets the PowerChannel tools for that run only (no global config is
touched) and a short brief: read once, post results and questions there, wait for answers with
`read(wait_seconds=...)`. PowerSpawn posts `started` / `finished` / `failed` / `timed out` as
`powerspawn`, and mirrors the worker's channel conversation into IAC.md. Grok doesn't support
channels yet; the API agents have no tools, so they never will.

Full guide, per-CLI support table and troubleshooting: **[docs/powerchannel.md](https://github.com/CynaCons/powerspawn/blob/main/docs/powerchannel.md)**.

## Resumable agents

Every spawn returns an `agent_id`, and every agent can be resumed: `resume(agent_id, prompt)`
sends a finished agent its next message in the **same conversation**. The coordinator no longer
has to keep a worker alive, polling a channel, just to ask a follow-up: let it finish, read its
result, and resume it when you have more to say. The agent keeps its `agent_id`, name,
`working_dir`, model, permissions and channel.

```text
spawn_codex(prompt="Find why the login test is flaky. Don't fix it yet.", name="auth-fix")
  → {"agent_id": "3f9a01bc", "name": "auth-fix", ...}
result(agent_id="3f9a01bc")
  → "The SMTP mock races the 2 s timeout in tests/test_login.py ..."
resume(agent_id="auth-fix", prompt="Good. Fix it that way and run the suite.")
  → same agent_id; it remembers what it found
```

| Provider | How PowerSpawn resumes it |
|---|---|
| Claude | `--session-id <uuid>` on spawn, `--resume <uuid>` on resume |
| Copilot | `--session-id=<uuid>` on spawn, `--resume=<uuid>` on resume |
| Gemini CLI | `--session-id <uuid>` on spawn, `--resume <uuid>` on resume |
| Grok | `--session-id <uuid>` on spawn, `--resume <uuid>` on resume |
| Codex | thread id from `thread.started`, then `codex exec … resume <id> -` |
| Cursor | chat id from the JSON result (`--output-format json`), then `--resume <id>` |
| OpenCode | `sessionID` from its JSON events, then `--session <id>` |
| Grok API, Gemini, Mistral | stateless APIs: PowerSpawn keeps the last 20 turns and replays them |

- `agent_id` also accepts the agent's name (the newest agent with that name).
- Resume works after PowerSpawn restarts: sessions are saved in `.powerspawn/sessions.json`
  next to IAC.md (newest 500 agents; `POWERSPAWN_SESSIONS_FILE` moves it).
- A running agent can't be resumed; wait for it (`result`, `wait_for_agents`). `list` shows
  the most recent resumable agents.
- CLI sessions live in each CLI's own store on this machine, keyed by project folder, so
  resume runs in the agent's original `working_dir`.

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

---

## Comparison with Other Frameworks

| Feature | PowerSpawn | AutoGen | CrewAI | LangGraph |
|---------|------------|---------|--------|-----------|
| Cross-model spawning | **Yes** (Claude + Codex + Copilot) | No | No | No |
| Model diversity | **GPT, Claude, Gemini** | Limited | Limited | Limited |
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
│ • GPT-5.1       │ │ • Claude models │ │ • GPT/Claude/   │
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

## Installation

PowerSpawn is a standard Python MCP server with a `powerspawn` command. It
runs in whatever folder your MCP client launches it from (normally your
project root), so one install works for every project.

### Requirements

- Python 3.10+ (or [uv](https://docs.astral.sh/uv/), which gets Python for you)
- The CLIs you want to spawn, on `PATH` and logged in: `claude`, `codex`,
  `copilot`, `gemini`, `grok`, `cursor-agent`.

### Option A: uvx (recommended, nothing to install)

```bash
uvx powerspawn
```

Add `"powerspawn[api]"` extras for the text-only API providers (Grok API, Gemini, Mistral):

```bash
uvx --from "powerspawn[api]" powerspawn
```

To run unreleased `main` instead of the PyPI release:
`uvx --from git+https://github.com/CynaCons/powerspawn powerspawn`.

### Option B: pip / pipx

```bash
pipx install "powerspawn[api]"
# or
pip install "powerspawn[api]"
```

This puts a `powerspawn` command on your PATH. `python -m powerspawn` does the same thing.

### Windows: Install PowerShell Core (required for Copilot shell commands)

Copilot CLI uses PowerShell Core (`pwsh`) for shell commands on Windows. Without it, file operations (Create, Edit, Read) work, but shell commands fail.

```powershell
winget install Microsoft.PowerShell
pwsh --version  # Should show PowerShell 7.x
```

### Configure your MCP client

#### Claude Code

```bash
# Available in every project (user scope)
claude mcp add --scope user powerspawn -- uvx powerspawn

# With API keys for the API providers
claude mcp add --scope user powerspawn -e XAI_API_KEY=... -e GEMINI_API_KEY=... -e MISTRAL_API_KEY=... \
  -- uvx --from "powerspawn[api]" powerspawn
```

Or check it into a project as `.mcp.json`:

```json
{
  "mcpServers": {
    "powerspawn": {
      "command": "uvx",
      "args": ["powerspawn"]
    }
  }
}
```

If you installed with pip/pipx, use `"command": "powerspawn", "args": []`.

#### VS Code / GitHub Copilot (`.vscode/mcp.json`)

```json
{
  "servers": {
    "powerspawn": {
      "type": "stdio",
      "command": "uvx",
      "args": ["powerspawn"],
      "cwd": "${workspaceFolder}"
    }
  }
}
```

#### Cursor (`.cursor/mcp.json` or `~/.cursor/mcp.json`)

```json
{
  "mcpServers": {
    "powerspawn": {
      "command": "uvx",
      "args": ["powerspawn"]
    }
  }
}
```

#### Codex CLI (`~/.codex/config.toml`)

```toml
[mcp_servers.powerspawn]
command = "uvx"
args = ["powerspawn"]
```

### Configuration

| What | Where |
|------|-------|
| API keys | `XAI_API_KEY`, `GEMINI_API_KEY`, `MISTRAL_API_KEY` in the client's `env` block (preferred), or an `api_keys.json` in `<project>/.powerspawn/` or the user config dir (`%APPDATA%\powerspawn\` / `~/.config/powerspawn/`) |
| Extra/changed models | A `models.json` in the same places. It only needs the providers and aliases you change; they're layered on top of the bundled registry. |
| Workspace | Defaults to the client's working directory; set `POWERSPAWN_WORKSPACE` to override |
| IAC.md log | `<project>/.powerspawn/IAC.md` (override with `POWERSPAWN_STATE_DIR`) |

### Update to latest version

`uvx` re-resolves on `uvx --refresh ...`; pip/pipx users run `pipx upgrade powerspawn` /
`pip install -U powerspawn`.

### Legacy: vendored submodule

Projects that vendor PowerSpawn as a `powerspawn/` folder keep working unchanged
(`python -m powerspawn.mcp_server` launched from the project root). In that layout
IAC.md stays inside `powerspawn/`.

### Developing PowerSpawn

```bash
git clone --recurse-submodules https://github.com/CynaCons/powerspawn
cd powerspawn
pip install -e ".[api,dev]"
pytest -q
```

The repo's own `.mcp.json` runs `python -m powerspawn`, i.e. this editable install.

## Quick Start

### With Claude Code

Once configured, these MCP tools are available:

```
mcp__powerspawn__spawn_claude     - Claude Code sub-agent (haiku/sonnet/opus/fable)
mcp__powerspawn__spawn_codex      - Codex sub-agent (GPT-6 Astra/Sol/Luna)
mcp__powerspawn__spawn_copilot    - Copilot sub-agent (Claude/GPT/Gemini/Grok)
mcp__powerspawn__spawn_grok       - Grok Build CLI sub-agent
mcp__powerspawn__spawn_opencode   - OpenCode sub-agent (free DeepSeek / GLM), PowerBoard card
mcp__powerspawn__list             - List running/completed agents
mcp__powerspawn__result           - Get agent result by ID
mcp__powerspawn__wait_for_agents  - Wait for all agents to complete
```

**Example prompt:**
> "Can you powerspawn a Codex to run the test suite while you review the code?"

### Standalone Python

```python
from powerspawn import spawn_claude, spawn_codex, spawn_copilot

# Spawn Claude for code review
result = spawn_claude("Review src/App.tsx for security issues")

# Spawn Codex for testing (preserves Claude rate limit)
result = spawn_codex("Run npm test and report failures")

# Spawn Copilot with any model (Claude, GPT, Gemini, Grok)
result = spawn_copilot("Analyze this codebase structure", model="gpt-6.1-sol")
result = spawn_copilot("Write documentation", model="gemini")
```

## Architecture

```
powerspawn/
├── mcp_server.py      # MCP server entry point (~500 lines)
├── spawner.py         # Core spawn logic for Claude/Codex
├── api_providers.py   # API provider implementations (Grok, Gemini, Mistral)
├── logger.py          # IAC.md logging with file locking
├── context_loader.py  # Example: future role-based context (not currently used)
├── parser.py          # Response parsing (JSON, JSONL)
├── __init__.py        # Package exports
├── requirements.txt   # Python dependencies (just 'mcp')
├── schemas/           # JSON output schemas
├── examples/          # Usage examples
├── site/              # Landing page (powerspawn.com)
├── README.md          # This file
├── MCP_DESIGN.md      # Detailed architecture docs
└── DESIGN.md          # Original design document
```

**Auto-generated files (gitignored):**
- `IAC.md` - Inter Agent Context (active agents + interaction history)

## Key Files

### Context Files (Auto-loaded by CLIs)

PowerSpawn relies on the CLI tools' built-in context loading:

| Agent | CLI | Auto-loads |
|-------|-----|------------|
| Claude | `claude` | `CLAUDE.md` from project root |
| Codex | `codex` | `AGENTS.md` from project root |
| Copilot | `copilot` | `AGENTS.md` from project root |

These files should contain:
- Project structure overview
- Key file locations
- Current sprint/iteration goals
- Role guidelines (do's and don'ts)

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

### AGENTS.md - Codex Agent Instructions
Auto-loaded by Codex CLI. Defines:
- Available tools and restrictions
- Output format expectations
- Project conventions
- Do's and don'ts

## MCP Tools Reference

### spawn_claude
```json
{
  "prompt": "Your task description",
  "model": "sonnet",        // haiku | sonnet | opus | fable (or opus-5.5, sonnet-5.5, fable-5.1, …)
  "timeout": 0,             // seconds; default 0 = no limit (see Timeouts)
  "working_dir": "C:/dev/_wt/task-1"   // optional; default: the workspace
}
```

### spawn_codex
Spawn a Codex CLI agent. Models follow the GPT‑6 Astra / Sol / Luna family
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
account and CLI version (currently `gpt-6.1-sol`), so a model OpenAI withdraws for your
plan can't break spawning.

**Codex GPT‑6 family (primary):**
| Alias | Resolves to | Role |
|-------|-------------|------|
| `astra` / `gpt-6-astra` | `gpt-6-astra` | Most capable — complex, long-horizon work |
| `sol` / `gpt-6.1-sol` | `gpt-6.1-sol` | Near-Astra quality, everyday choice (needs Codex CLI ≥ 0.158) |
| `gpt-6-sol` | `gpt-6-sol` | Previous Sol |
| `luna` / `gpt-6-luna` | `gpt-6-luna` | Fast / cost-efficient |

Also accepted: prior-gen `gpt-5.6-sol`, `gpt-5.6-terra` (`terra` / `tera`), `gpt-5.6-luna`, `gpt-5.5` (retires from Codex 2026-10-14), `codex` → `gpt-6.1-sol`, `codex-mini` → Luna. Retired `gpt-5.4*` / `gpt-5.3-codex*` / older ids were removed.

### spawn_copilot
```json
{
  "prompt": "Your task description",
  "model": "claude-opus-5.5",
  "timeout": 0,    // seconds; default 0 = no limit (see Timeouts)
  "working_dir": "C:/dev/_wt/task-1"   // optional; default: the workspace
}
```

**Copilot models (examples):** `claude-opus-5.5` (default), `claude-sonnet-5.5`, `claude-fable-5.1`, `gpt-6.1-sol`, `gpt-6-astra`, `gemini-3.8-flash`, `grok-4.7`, `kimi-k3`, `auto`, …

### spawn_grok
Spawn a Grok CLI agent (Grok Build) in headless single-turn mode. Requires
`grok` on PATH and a `grok login` session (grok.com account) — no API key.
```json
{
  "prompt": "Your task description",
  "model": "grok-4.6",           // default; also grok-4.7, grok-4.5 (see `grok models`)
  "force": true,                // default: auto-approve tools, edits applied; false = plan mode
  "timeout": 0,                 // seconds; default 0 = no limit
  "working_dir": "C:/dev/_wt/task-1",  // optional; default: the workspace
  "system_prompt": "Optional extra rules (appended via --rules)"
}
```
**Notes:** The prompt is passed via `--prompt-file`, so long spec prompts do
not hit the Windows ~8 KB command-line limit. Default model is **`grok-4.6`**
(the newest model `grok models` lists on CLI 1.0.30; pass `grok-4.7` once your CLI
offers it). Legacy aliases (`build`, `composer`, `composer-2.5`, …) resolve to the default.

### spawn_grok_api
Legacy Grok via X.ai API (text response only). Needs `XAI_API_KEY`.
```json
{
  "prompt": "Your task description",
  "model": "grok-4.7",           // default; also grok-4.6, grok-4.5, grok-4.3, grok-4.20*, grok-build
  "system_prompt": "Optional role context"
}
```
**Note:** API agent - returns text only, cannot modify files.

### spawn_gemini
Spawn a Gemini sub-agent via Google API (text response only).
```json
{
  "prompt": "Your task description",
  "model": "gemini-pro"  // gemini-pro (3.1 Pro, default) | gemini-flash (3.8 Flash) | gemini-flash-lite
}
```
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

### Every spawn_* also takes
```json
{
  "name": "auth-fix",       // optional unique agent name (default: <cli>-<4 hex>)
  "channel": "release"      // optional PowerChannel channel, or "dedicated" for dm-<name>
                            // (Claude, Codex, Copilot, Cursor, Gemini CLI, OpenCode only)
}
```
See [docs/powerchannel.md](https://github.com/CynaCons/powerspawn/blob/main/docs/powerchannel.md).

### resume
```json
{
  "agent_id": "3f9a01bc",   // from spawn_*, or the agent's name
  "prompt": "Next message; the agent remembers the earlier turns",
  "timeout": 0,             // optional; default as for spawn_*
  "model": "sonnet",        // optional; default: the agent's model
  "channel": "release"      // optional; default: the agent's channel ("none" for none)
}
```
Continues a finished agent's conversation (see [Resumable agents](#resumable-agents)). Returns at
once with the same `agent_id`; collect with `result`.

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

### wait_for_agents
Blocks until all running agents complete. Returns all results.

### verify_providers_availability
Reports which `spawn_*` tools can run on this machine: CLI providers are checked on
PATH, API providers by API key. Missing ones come with a hint and an install link.
CLI logins aren't checked; a missing login shows up when you spawn.

## Use Cases

### 1. Parallel Test + Review
```
Coordinator: "Spawn Codex to run tests while I review the PR"
→ Codex runs tests (doesn't consume Claude rate limit)
→ Claude reviews code
→ Both results collected
```

### 2. Research Task
```
Coordinator: "Powerspawn an Opus agent to research multi-agent patterns"
→ Opus agent does deep research with web search
→ Results written to IAC.md
→ Coordinator summarizes findings
```

### 3. Large Refactoring
```
Coordinator: "Spawn 4 agents to migrate different test file groups"
→ Agent 1: tests/editor/01-10
→ Agent 2: tests/editor/11-20
→ Agent 3: tests/editor/21-30
→ Agent 4: tests/editor/31-40
→ All run in parallel, results collected
```

## Configuration

Environment variables:
- `ANTHROPIC_API_KEY` - For Claude agents
- `OPENAI_API_KEY` - For Codex agents

Agent defaults are in the MCP server. Override via tool parameters.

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

## Deep Dive: Design Philosophy

For a comprehensive understanding of PowerSpawn's architecture and the reasoning behind our design decisions, read **[DESIGN.md](DESIGN.md)**.

Key highlights:
- **Why deterministic logging?** Agents are 95% unreliable at self-reporting (Section 6.1)
- **Layered supervision model** - User → Coordinator → Python → Sub-agents (Section 2.3)
- **The Determinism Principle** - Everything that CAN be done deterministically SHOULD be (Section 2.1)
- **Agent capability matrix** - When to use Claude vs Codex (Section 11)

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

This was fixed in PowerSpawn v1.6.2 (spawner.py:611).

---

## Roadmap

- [x] Landing page at powerspawn.com
- [x] GitHub Copilot integration (spawn_copilot)
- [x] API agents: Grok, Gemini, Mistral
- [x] Unit and integration test suite
- [x] Workers on PowerChannel channels: unique names, questions while running (1.12.0)
- [ ] MCP Registry listing (publish workflow ready)
- [ ] Resume a sleeping worker when its dedicated channel gets a message

## License

MIT - Use it, fork it, improve it.

---

**Built with AI, for AI orchestration.**

*Part of the [PowerTimeline](https://github.com/CynaCons/powertimeline) project.*
