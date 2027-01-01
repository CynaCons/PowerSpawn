<!-- mcp-name: io.github.CynaCons/powerspawn -->
<p align="center">
  <img src="https://raw.githubusercontent.com/CynaCons/PowerSpawn/main/site/family/marks/spawn.svg" width="72" height="72" alt="">
</p>

<h1 align="center">PowerSpawn: run AI coding agents from one place</h1>

<p align="center">
  <b>One MCP server that spawns Claude, Codex, Copilot, Gemini, Cursor, Grok and OpenCode agents.</b><br>
  Cross-model, resumable and on the record: every prompt and result lands in <code>IAC.md</code> and on your Agent Board.
</p>

<p align="center">
  <a href="https://github.com/CynaCons/PowerSpawn/releases/latest"><img alt="Latest release" src="https://img.shields.io/github/v/release/CynaCons/PowerSpawn?label=release&color=6a4bd6"></a>
  <a href="https://github.com/CynaCons/PowerSpawn/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/CynaCons/PowerSpawn/actions/workflows/ci.yml/badge.svg"></a>
  <a href="https://modelcontextprotocol.io"><img alt="MCP server" src="https://img.shields.io/badge/MCP-server-14181A"></a>
  <img alt="Python 3.10+" src="https://img.shields.io/badge/python-3.10%2B-14181A">
  <a href="https://github.com/CynaCons/PowerSpawn/blob/main/LICENSE"><img alt="MIT license" src="https://img.shields.io/badge/license-MIT-14181A"></a>
  <a href="https://glama.ai/mcp/servers/CynaCons/PowerSpawn"><img alt="Glama listing and score" src="https://glama.ai/mcp/servers/CynaCons/PowerSpawn/badges/score.svg"></a>
</p>

<p align="center">
  <a href="https://powerspawn.com">powerspawn.com</a> ·
  <a href="#install-in-one-minute">Install</a> ·
  <a href="#examples">Examples</a> ·
  <a href="docs/REFERENCE.md">Reference</a> ·
  <a href="AGENTS.md">For agents: AGENTS.md</a> ·
  <a href="https://github.com/CynaCons/PowerSpawn/releases">Releases</a> ·
  <a href="https://github.com/CynaCons/PowerSpawn/discussions">Discussions</a>
</p>

![Four agents started by PowerSpawn, each in its own lane on a PowerScroll Agent Board: copilot-docs failed and is waiting for you, claude-pdf and gemini-tax are halfway through their checklists, codex-billing finished its card](https://raw.githubusercontent.com/CynaCons/PowerSpawn/main/docs/assets/board-lanes.png)

<sub>Captured from the real app: PowerSpawn's own board reporting code created, claimed and closed these cards on a live PowerScroll notebook.</sub>

Your coding assistant becomes a coordinator. Ask it to *"spawn a Codex to fix the flaky test
while you review the PR"* and PowerSpawn starts a real `codex` CLI agent in your project,
tracks it, and hands back its result. Each worker runs on the CLI subscription you already
pay for, so one rate limit stops being your ceiling.

- **Cross-model.** Seven CLI agents that edit files and run commands, plus Gemini, Grok and
  Mistral API agents for second opinions. Mix them in one session.
- **Deterministic oversight.** PowerSpawn, not the model, records every prompt and result in
  `IAC.md` and reports every start and finish to your Agent Board.
- **Long-lived workers.** Every agent can be resumed with its next message, even after a restart.
- **Agents that talk.** Workers can join a [PowerChannel](https://github.com/CynaCons/PowerChannel)
  channel to post results and ask you questions while they run.
- **Zero infrastructure.** A Python MCP server on your machine. No accounts, no database, no cloud.

## Install in one minute

You need [uv](https://docs.astral.sh/uv/) (it fetches Python for you) and the agent CLIs you
want to use, logged in: `claude`, `codex`, `copilot`, `gemini`, `cursor-agent`, `grok`, `opencode`.

**Claude Code**, for every project:

```bash
claude mcp add --scope user powerspawn -- uvx --from git+https://github.com/CynaCons/PowerSpawn powerspawn
```

**Any MCP client** (`.mcp.json`, Cursor, Claude Desktop):

```json
{
  "mcpServers": {
    "powerspawn": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/CynaCons/PowerSpawn", "powerspawn"]
    }
  }
}
```

<details>
<summary>VS Code / Copilot, Codex CLI, pip, API keys, extras</summary>

**VS Code / GitHub Copilot** (`.vscode/mcp.json`):

```json
{
  "servers": {
    "powerspawn": {
      "type": "stdio",
      "command": "uvx",
      "args": ["--from", "git+https://github.com/CynaCons/PowerSpawn", "powerspawn"],
      "cwd": "${workspaceFolder}"
    }
  }
}
```

**Codex CLI** (`~/.codex/config.toml`):

```toml
[mcp_servers.powerspawn]
command = "uvx"
args = ["--from", "git+https://github.com/CynaCons/PowerSpawn", "powerspawn"]
```

**pip / pipx:** `pipx install "git+https://github.com/CynaCons/PowerSpawn"` puts a `powerspawn` command on your PATH; use
`"command": "powerspawn"` in your client.

**Extras:** `powerspawn[api]` adds the Gemini, Grok and Mistral API agents (keys in the client's
`env`: `GEMINI_API_KEY`, `XAI_API_KEY`, `MISTRAL_API_KEY`); `powerspawn[channel]` adds
PowerChannel; `powerspawn[plan]` adds PowerPlan's locked plan writes for `kickoff_plan`.
With uvx: `uvx --from "powerspawn[api,channel,plan] @ git+https://github.com/CynaCons/PowerSpawn" powerspawn`.

**Windows + Copilot:** install PowerShell 7 (`winget install Microsoft.PowerShell`); Copilot runs
its shell commands with `pwsh`.

**Update:** `uvx --refresh --from git+https://github.com/CynaCons/PowerSpawn powerspawn` (pipx: `pipx upgrade powerspawn`).

</details>

> PowerSpawn is not on PyPI yet, so the commands above install the latest release from GitHub.
> Once it is, `uvx powerspawn` will do the same.

Check what your machine can run: ask your assistant to call `verify_providers_availability`.

## Before your first spawn: workers don't ask

A worker runs without a person at the keyboard, so nobody could answer an approval prompt.
**Most CLI workers therefore start with approval prompts off, and Codex without its sandbox**:
they can edit files, run commands and use the network with your user's rights, without asking.

| Worker | Started with | To change it |
|---|---|---|
| Claude | `--dangerously-skip-permissions` | `dangerously_skip_permissions=false` on `spawn_claude` |
| Codex | `--dangerously-bypass-approvals-and-sandbox` | no option yet |
| Copilot | `--allow-all-tools --allow-all-paths` | no option yet |
| Grok | `--always-approve` | `force=false` on `spawn_grok`: it plans and changes nothing |
| OpenCode | `--auto` | no option yet |
| Cursor, Gemini CLI | no automatic approval | `force=true` / `yolo=true` turns it on |
| API agents (Gemini, Grok, Mistral) | text only: they can't touch your files | |

- Spawn workers only in projects you trust, with prompts you would run yourself.
- Give each one its own git worktree (`working_dir`) and read the diff before you merge. A worktree
  keeps work apart; it does not lock the worker in.
- For work you would not run on your own machine, run your assistant and PowerSpawn in a container or VM.

## Examples

Say it in plain words to your coding assistant; it calls the tools.

**Two models at once.** *"Spawn a Codex to run the test suite and fix what fails, and ask
Gemini to review src/auth.ts."*

```text
spawn_codex(prompt="Run npm test and fix the failures", name="codex-tests")
spawn_gemini(prompt="Review this file for security issues: …")
wait_for_agents()
  → codex-tests: fixed 2 tests in tests/login.spec.ts, suite green (148 passed)
  → gemini: 3 findings, the first: the session cookie is missing SameSite …
```

**Split a big job.** *"Migrate the editor tests to the new helpers: four agents, one folder each,
each in its own worktree."*

```text
spawn_claude(prompt="Migrate tests/editor/01-10 …", working_dir="../wt/a", name="mig-a")
spawn_codex (prompt="Migrate tests/editor/11-20 …", working_dir="../wt/b", name="mig-b")
…
```

**Follow up without keeping a worker alive.** *"Ask the auth-fix agent to fix it the way it suggested."*

```text
resume(agent_id="auth-fix", prompt="Good. Fix it that way and run the suite.")
```

**Watch it all on a board.** Add `board_port=41777` and every worker gets a card on the Agent
Board of your open [PowerScroll](https://github.com/CynaCons/PowerScroll) notebook (below).

## The tools

| Tool | What it does |
|---|---|
| `spawn_claude`, `spawn_codex`, `spawn_copilot`, `spawn_gemini_cli`, `spawn_cursor`, `spawn_grok`, `spawn_opencode` | Start a CLI agent that edits files and runs commands in your project. Returns an `agent_id` at once. |
| `spawn_gemini`, `spawn_grok_api`, `spawn_mistral` | Ask an API model. Text only: the coordinator applies what it says. |
| `list`, `result`, `wait_for_agents` | See running and finished agents, read a result (`agent_ids` reads several in one call), wait for all. |
| `terminate_agent` | Stop a running agent now (by id, name, `"all"`, or several with `agent_ids`): its process tree is killed and it is recorded as terminated. |
| `resume` | Send a finished agent its next message in the same conversation. |
| `kickoff_plan`, `sync_plan` | Put a PowerPlan iteration's tasks on the Agent Board as cards (with ready `spawn_*` calls), and keep plan and board in step. |
| `verify_providers_availability` | Which agents this machine can run, with install hints. |

Every `spawn_*` takes `prompt`, and optionally `model`, `effort`, `name`, `working_dir`, `timeout`,
`board` / `board_port` / `board_card`, `plan` / `plan_iteration` / `plan_task` and (most
CLIs) `channel`. Full arguments and model aliases:
[docs/REFERENCE.md](docs/REFERENCE.md).

| Provider | Tool | Edits files | Good for |
|---|---|---|---|
| Claude Code | `spawn_claude` | yes | Hard reasoning, reviews (Haiku, Sonnet, Opus 5.5, Fable 5.2) |
| Codex | `spawn_codex` | yes | Code and tests (GPT-6.3 Astra, 6.2 Sol, 6.1 Terra, 6 Luna) |
| GitHub Copilot | `spawn_copilot` | yes | Many vendors' models behind one CLI (GPT-6.3 Astra, Fable 5.2, Gemini 4, Grok 4.7) |
| Gemini CLI | `spawn_gemini_cli` | yes | Gemini 4 Carbon / Neon / Hydrogen (needs a Gemini API key) |
| Cursor | `spawn_cursor` | yes (`force`) | Cursor's agent; `model="auto"` on the Free plan |
| Grok Build | `spawn_grok` | yes | Grok 4.7 (default) / 4.6 / 4.5 |
| OpenCode | `spawn_opencode` | yes | Free models (DeepSeek V4.1 Flash, GLM 5.3 Flash), live board steps |
| Gemini API | `spawn_gemini` | no | Second opinions, summaries (Gemini 4 Carbon) |
| Grok API | `spawn_grok_api` | no | Text-only fallback |
| Mistral API | `spawn_mistral` | no | Code review, drafting |

## Effort level

Every `spawn_*` and `resume` takes `effort`: how hard the model should think. Leave it out and
you get the provider's default, with the same call as before.

```text
spawn_codex(prompt="Find the race in the job queue", model="sol", effort="xhigh")
```

| Tool | Levels (not every model takes all) | How it is passed |
|---|---|---|
| `spawn_claude` | low, medium, high, xhigh, max | `--effort` |
| `spawn_codex` | low, medium, high, xhigh, max, ultra, persistent | `-c model_reasoning_effort` |
| `spawn_copilot` | none, minimal, low, medium, high, xhigh, max | `--reasoning-effort` |
| `spawn_grok` | low, medium, high, xhigh | `--reasoning-effort` |
| `spawn_opencode` | none, minimal, low, medium, high, xhigh, max | model variant `provider/model#level` |
| `spawn_cursor` | only models with variants in `models.json` | part of the model name |
| `spawn_gemini_cli` | minimal, low, medium, high, xhigh | thinking level in `.gemini/settings.json`, restored after the run |
| `spawn_gemini` | minimal, low, medium, high, xhigh | `thinking_level` |
| `spawn_grok_api` | none, low, medium, high, xhigh | `reasoning_effort` |
| `spawn_mistral` | none, low, medium, high, max | `reasoning_effort` |

A level the model does not take is refused before the agent starts, and the error lists the
ones it does. Per model levels and limits: [docs/REFERENCE.md](docs/REFERENCE.md#effort).

## Watch your agents on an Agent Board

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
| `41778` | standalone PowerBoard | `powerboard-mcp` from PowerBoard's latest release (`powerboard-mcp.tgz`) |
| other | either app with a changed bridge port | `powerboard-mcp`, with the port passed on |

Turn on the app's Agent bridge (Settings) and keep the notebook open. Set
`POWERSPAWN_BOARD_PORT` once to report every spawn without passing it each
time. `spawn_opencode` always reports and also hands its agent the board tools
for live checklist steps and notes.

| Env var | Default | Purpose |
|---------|---------|---------|
| `POWERSPAWN_BOARD_PORT` | unset | Default `board_port` for every spawn; setting it turns reporting on for all agents. |
| `POWERBOARD_MCP_COMMAND` | PowerBoard's release tarball, `powerboard-mcp.tgz` (port 41777: PowerScroll's, `powerscroll-mcp.tgz`) | Board MCP server command line (or a JSON array). Legacy alias `POWERSCROLL_MCP_COMMAND` is still read; `POWERBOARD_*` wins. |
| `POWERBOARD_BOARD` | first board | Board id or title to report to (`board` argument overrides); setting it turns reporting on for all agents. Legacy alias `POWERSCROLL_BOARD` is still read. |
| `POWERSPAWN_BOARD` | `on` | `off` disables board reporting; `all` reports every spawn, even without a board or port. |

![The same four agents as cards: two in progress with ticked checklists, one done, and one waiting for feedback with the error from its failed run](https://raw.githubusercontent.com/CynaCons/PowerSpawn/main/docs/assets/board-cards.png)

### OpenCode agents report live, step by step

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

- **Standalone** — open `PowerBoard.html` ([live demo](https://cynacons.github.io/PowerBoard/));
  its `powerboard-mcp` server listens on port 41778. This is the default:
  PowerSpawn runs it from PowerBoard's latest release (`powerboard-mcp.tgz`).
- **Embedded in PowerScroll** — open a
  [PowerScroll](https://github.com/CynaCons/PowerScroll) notebook with a board
  and its Agent bridge on; the board is served by `powerscroll-mcp`. Use
  `board_port=41777` and PowerSpawn runs that server instead.

Only the configuration changes between the two hosts — the tools
(`board_list`, `card_create`, …) are identical. PowerSpawn does steps 1 and 3
itself, so the card is right even when a model ignores the board instructions.
A missing board never fails a spawn; the result says why the card was skipped.

## From a plan to the board to the agents

This is where the [Power tools](#part-of-power-tools-for-ai-agents) meet: you write and review the plan in
[PowerPlan](https://github.com/CynaCons/powerplan), PowerSpawn turns its tasks into cards and
workers, and the plan ticks itself as they finish.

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

## Part of Power Tools for AI agents

PowerSpawn is one of nine local-first tools for working with coding agents. Each works on its
own; together they cover the request, plan, work, talk, review and
agreement.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/CynaCons/PowerSpawn/main/site/family/power-tools-dark.svg">
  <img alt="How Power Tools for AI agents fit together: PowerFlow works out what you mean and guides the work from your words to the answer. PowerPlan holds the plan in PLAN.md and kicks it off to the Agent Board, in a PowerScroll notebook or standalone PowerBoard, and ticks flow back. PowerSpawn starts the agents and puts each one on the board. PowerChannel carries agent conversations, PowerRoadmap presents the plan as a Gantt chart, and PowerConsensus has agents agree on one document, and PowerGit is where you review what the agents changed." src="https://raw.githubusercontent.com/CynaCons/PowerSpawn/main/site/family/power-tools-light.svg" width="100%">
</picture>

| Tool | What it is | With PowerSpawn |
|---|---|---|
| <img src="https://raw.githubusercontent.com/CynaCons/PowerFlow/main/site/family/marks/flow.svg" width="22" height="22" alt=""><br><a href="https://github.com/CynaCons/PowerFlow">PowerFlow</a> | Helps your agent work out what you mean, and remember what it learns. [Website](https://cynacons.github.io/PowerFlow/) | Hands work to other providers through PowerSpawn, each with a complete brief. |
| <img src="https://raw.githubusercontent.com/CynaCons/PowerSpawn/main/site/family/marks/plan.svg" width="22" height="22" alt=""><br><a href="https://github.com/CynaCons/powerplan">PowerPlan</a> | Your `PLAN.md` as an editor for you and an MCP API for your agents. [Website](https://cynacons.github.io/powerplan/) | `kickoff_plan` puts an iteration on the board; workers tick their tasks when they succeed. |
| <img src="https://raw.githubusercontent.com/CynaCons/PowerSpawn/main/site/family/marks/board.svg" width="22" height="22" alt=""><br><a href="https://github.com/CynaCons/PowerBoard">PowerBoard</a> | A task board for people and agents, in one editable HTML file. [Website](https://cynacons.github.io/PowerBoard/) | `board_port=41778` puts every worker on the standalone board. |
| <img src="https://raw.githubusercontent.com/CynaCons/PowerSpawn/main/site/family/marks/spawn.svg" width="22" height="22" alt=""><br>**PowerSpawn** | Starts Claude, Codex, Gemini and other coding agents, and keeps a paper trail. [Website](https://powerspawn.com/) | *This repository.* |
| <img src="https://raw.githubusercontent.com/CynaCons/PowerSpawn/main/site/family/marks/channel.svg" width="22" height="22" alt=""><br><a href="https://github.com/CynaCons/PowerChannel">PowerChannel</a> | Named channels where the agents you have open talk to each other. [Website](https://cynacons.github.io/PowerChannel/) | `channel="release"` on a spawn joins the worker to a channel. |
| <img src="https://raw.githubusercontent.com/CynaCons/PowerSpawn/main/site/family/marks/scroll.svg" width="22" height="22" alt=""><br><a href="https://github.com/CynaCons/PowerScroll">PowerScroll</a> | A visual notebook in one HTML file, with an Agent Board and plan pages. [Website](https://cynacons.github.io/PowerScroll/) | `board_port=41777` puts every worker on the notebook's Agent Board. |
| <img src="https://raw.githubusercontent.com/CynaCons/PowerSpawn/main/site/family/marks/roadmap.svg" width="22" height="22" alt=""><br><a href="https://github.com/CynaCons/powerroadmap">PowerRoadmap</a> | Calendar-true Gantt charts you can present, in one HTML file. [Website](https://cynacons.github.io/powerroadmap/) | — |
| <img src="https://raw.githubusercontent.com/CynaCons/PowerSpawn/main/site/family/marks/consensus.svg" width="22" height="22" alt=""><br><a href="https://github.com/CynaCons/PowerConsensus">PowerConsensus</a> | Agents from different vendors agree on one document, measured and recorded. [Website](https://cynacons.github.io/PowerConsensus/) | Its authors and judges are PowerSpawn workers, one resumed session each. |
| <img src="https://raw.githubusercontent.com/CynaCons/PowerSpawn/main/site/family/marks/git.svg" width="22" height="22" alt=""><br><a href="https://github.com/CynaCons/PowerGit">PowerGit</a> | A desktop git client where your coding agents bring their work for your review. [Website](https://cynacons.github.io/PowerGit/) | — |

Run the family together (Claude Code, Cursor or any `.mcp.json`):

```json
{
  "mcpServers": {
    "powerspawn": { "command": "uvx", "args": ["--from", "git+https://github.com/CynaCons/PowerSpawn", "powerspawn"] },
    "powerplan":  { "command": "uvx", "args": ["powerplan-mcp"] }
  }
}
```

## Why it works this way

- **Your subscriptions, not new API bills.** CLI agents use the logins you already have; hit
  Claude's limit and spawn Codex instead.
- **Deterministic, not hopeful.** Models are unreliable at reporting on themselves, so the
  server does it: `IAC.md` logs every prompt and result, and the board card opens and closes
  even when a model ignores its instructions.
- **Lean coordinator context.** Workers read the files and run the tests; the coordinator gets
  a summary back and stays focused on the plan.
- **Your project briefs every worker.** Your `AGENTS.md` is handed to every worker, whatever CLI
  runs it.

More on the design: [DESIGN.md](DESIGN.md) (the reasoning) and the
comparison with AutoGen, CrewAI and LangGraph in [docs/REFERENCE.md](docs/REFERENCE.md#comparison-with-other-frameworks).

## Questions and ideas

Ask in [Discussions](https://github.com/CynaCons/PowerSpawn/discussions). For a bug, open an
[issue](https://github.com/CynaCons/PowerSpawn/issues).

## Develop

```bash
git clone --recurse-submodules https://github.com/CynaCons/PowerSpawn
cd PowerSpawn
pip install -e ".[api,dev]"
pytest -q
```

The repo's `.mcp.json` runs this editable install. Projects that vendor PowerSpawn as a
`powerspawn/` folder keep working (`python -m powerspawn.mcp_server` from the project root).
Merging a version bump to `main` tags and publishes the release
([publish.yml](.github/workflows/publish.yml)).

## License

MIT. Use it, fork it, improve it.
