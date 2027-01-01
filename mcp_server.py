#!/usr/bin/env python3
"""
MCP Agent Spawner Server v1.20.2

Exposes agent spawning as MCP tools for Claude Code.
Uses modular provider architecture and singleton state management.

Tools:
  spawn_claude, spawn_codex, spawn_copilot, spawn_opencode, spawn_grok, spawn_gemini_cli, spawn_cursor (CLI)
  spawn_grok_api, spawn_gemini, spawn_mistral (API)

Management:
  resume, list, result, wait_for_agents

PowerPlan:
  kickoff_plan, sync_plan

Configuration:
  - api_keys.json (local file)
  - Environment variables
  - models.json (model aliases)

Changelog v1.20.2:
  - The MCP Registry, README and powerspawn.com title say what PowerSpawn does:
    "PowerSpawn: run AI coding agents from one place". No change to the tools.

Changelog v1.20.1:
  - README, REFERENCE, AGENTS and powerspawn.com say that most CLI workers start with
    approval prompts off (Codex without its sandbox), per worker, and what can be changed.
  - The server reports the package version to its client (it still said 1.19.0).
Changelog v1.20.0:
  - Every spawn_* and resume take `effort`, the reasoning effort level (default: the
    provider's own). models.json lists the levels per provider and model; an unsupported
    one is refused before the agent starts. spawn, list and result show it. A resume
    keeps it, and drops it with a warning if the new model can't take it.
  - Cursor takes effort only for models with variants listed in models.json. Gemini CLI
    takes it through <working_dir>/.gemini/settings.json, restored after the run.
  - spawn_mistral works with mistralai 2.x (the import moved); the minimum is now 2.1.0.
    google-genai minimum is now 1.56.0.
  - Claude aliases opus-5.6 and sonnet-5.6.
Changelog v1.19.0:
  - Batch: result takes agent_ids (up to 50) and returns {results, counts} in one call;
    terminate_agent takes agent_ids and stops several agents in one call.
Changelog v1.18.1:
  - Gemini CLI: argon / gemini-4-argon now resolve to gemini-4-carbon (Argon retired
    15 Dec 2026), matching the Gemini API provider.
Changelog v1.18.0:
  - Model refresh (Dec 2026): Codex GPT-6.3 Astra (astra), GPT-6.2 Sol (sol, registry
    default), GPT-6.1 Terra (terra), GPT-6.2 Astra; Claude Fable 5.2 (fable-5.2) on
    Claude, Copilot and Cursor; Gemini 4 Carbon / Neon / Hydrogen (Gemini API default
    Carbon; Argon, retired 15 Dec, resolves to Carbon); Grok CLI default grok-4.7.
  - Copilot ids retired 14 Dec 2026 removed (Fable 5, Haiku 4.5, Gemini 3.8 Flash,
    Gemini 4 Argon, Grok 4.6, Kimi K3); grok-build-0.1 (ended 19 Nov) removed.
Changelog v1.17.1:
  - terminate_agent records the agent as terminated before killing it, so the killed
    thread's own result can never win the race (seen on Windows CI).
Changelog v1.17.0:
  - terminate_agent(agent_id | name | "all"): kills a running agent's CLI process tree and
    records it as terminated; a CLI agent with a saved session can be resumed later.
  - CLI processes start in their own process group on Linux/macOS, so a timeout kill
    reaches the CLI's tree and never this server.
Changelog v1.16.2:
  - Board reporting to a standalone PowerBoard (board_port=41778) runs powerboard-mcp from
    PowerBoard's GitHub release tarball by default, so nothing needs installing first.
  - New README, docs/REFERENCE.md and AGENTS.md; install from git (not on PyPI yet).
Changelog v1.16.1:
  - kickoff_plan / sync_plan also recognise cards kicked off from a PowerScroll plan page,
    whose marker names the plan by file name only.
Changelog v1.16.0:
  - PowerPlan link. `kickoff_plan(plan, plan_iteration?, board?, board_port?, dry_run?)`
    loads an iteration onto an Agent Board: one card per task (labels: version, work
    package, plan; checklist: its subtasks; assignee: its [agent: x] tag or the plan's
    **Agent:**). Ticked tasks go to Done, "Owner request" tasks wait on the owner. A marker
    line in each card's description links it to its task, so a second kick-off only adds
    what is missing. The result lists a ready spawn_* call per To do card.
  - `sync_plan(plan, ...)`: a card in Done ticks its task (with the card's assignee as the
    agent tag); a ticked task moves its card to Done.
  - Every spawn_* takes `plan`, `plan_iteration`, `plan_task` and `board_card`: the worker
    is told its plan, iteration, task and card; with board_card PowerSpawn takes that card
    over (claim, doing) instead of making a new one; on success it ticks the plan task
    itself. Plan writes go through powerplan (pip install powerplan-mcp), locked.
Changelog v1.15.0:
  - Resumable agents: new `resume(agent_id, prompt)` tool sends a finished agent its next
    message in the same conversation, under the same agent_id, name, working_dir, model,
    permissions and channel. No more keeping a worker alive on PowerChannel for follow-ups.
    Native CLI sessions: Claude, Copilot, Gemini CLI and Grok get a PowerSpawn-chosen
    --session-id and are resumed with --resume; Codex (thread.started id, `exec resume`),
    Cursor (JSON result session_id, --resume) and OpenCode (sessionID, --session) report
    theirs. The API agents (Grok API, Gemini, Mistral) replay their last 20 turns.
  - Sessions persist in <state dir>/sessions.json (next to IAC.md; POWERSPAWN_SESSIONS_FILE
    overrides), so resume works after PowerSpawn restarts. `agent_id` also takes a name.
  - result shows session_id, resumable and turn; list shows recent resumable agents.
  - spawn_cursor reads the CLI's JSON result (--output-format json) instead of plain text.
  - CLI spawns without working_dir record the workspace, so a resume runs in the same place.
Changelog v1.14.0:
  - Agent Board reporting for every spawn_*: pass `board` (id or title) and/or
    `board_port` (41777 = PowerScroll notebook's Agent Board, 41778 = standalone
    PowerBoard) and PowerSpawn creates the worker's card in doing when it starts
    and closes it with the result (done, or waiting on failure). The card is made
    beside the agent, so the start is not delayed; result shows board_card.
  - POWERSPAWN_BOARD_PORT sets a default port; POWERSPAWN_BOARD=all reports every spawn.
  - Port 41777 uses powerscroll-mcp from PowerScroll's latest GitHub release
    (npm's powerscroll-mcp 0.67.1 has no board tools). spawn_opencode takes board_port.
Changelog v1.13.0:
  - CLI spawns (claude, codex, copilot, cursor, gemini_cli, opencode, grok) no
    longer have a kill timer by default (was 600 s for Claude and Grok, 900 s for
    the others, 300 s for Gemini CLI), which killed long coding tasks and workers
    waiting on PowerChannel.
  - Pass timeout=<seconds> to limit one spawn, or set POWERSPAWN_TIMEOUT to give
    every spawn without a timeout a limit; timeout=0 means no limit.
  - With no limit, a channel worker waits up to 12 h for one answer (was 600 s).
  - spawn_grok defaults to force=true (--always-approve): without it PowerSpawn ran
    Grok in plan mode, so workers only proposed changes. force=false keeps plan mode.
  - spawn_grok reads the CLI's JSON result (--output-format json): success needs
    exit 0, no {"type":"error"} object, stopReason end_turn and non-empty text;
    cost, usage and session id are now reported.
Changelog v1.12.1:
  - Codex workers on a channel get default_tools_approval_mode='approve' for the
    PowerChannel server: without it `codex exec` refused calls that needed
    approval (seen with bypass_sandbox=False).
  - Guide: coordinators can use PowerChannel 0.6's standby instead of waiting in read.
  - Publish workflow runs in the "pypi" environment.
Changelog v1.12.0:
  - PowerChannel integration (optional; `pip install "powerspawn[channel]"`).
    Every spawn_* takes `name` (unique agent name, default <cli>-<4 hex>), and
    the Claude, Codex, Copilot, Cursor, Gemini CLI and OpenCode spawns take
    `channel` (a feature channel, or "dedicated" for dm-<name>). With a channel
    the worker gets the PowerChannel MCP for that run only, a brief (read once,
    post results and questions, ask-and-wait limits), and PowerSpawn posts
    started / finished / failed / timed out as "powerspawn", mirrored into
    IAC.md. list and result show name and channel. Guide: docs/powerchannel.md.
  - spawn_cursor and spawn_gemini_cli pass the prompt on stdin (a multi-line
    prompt passed as an argument lost every flag after its first newline on
    Windows). spawn_gemini_cli exposes timeout and working_dir.
  - IAC.md: a failure whose error holds backslashes (Windows paths) no longer
    crashes the logger (re.sub "bad escape" error).
  - MCP server instructions describe spawning, results and channels.
Changelog v1.11.2:
  - Board cards no longer get skipped when PowerSpawn starts the board hub
    itself (standalone PowerBoard on 41778): "No PowerBoard/PowerScroll ... is
    connected" is retried for 15 s, longer than the app's 10 s redial backoff.
Changelog v1.11.1:
  - spawn_codex, spawn_copilot and spawn_cursor expose `timeout` (default now
    900 s, was an undocumented 300 s that killed real coding tasks) and
    `working_dir`; spawn_claude and spawn_grok expose `working_dir`. spawn_claude
    now really defaults to the 600 s its schema advertises.
Changelog v1.11.0:
  - Board reporting now targets PowerBoard (providers/powerboard.py). PowerBoard
    runs standalone (PowerBoard.html, served by powerboard-mcp on port 41778) or
    embedded in a PowerScroll notebook (powerscroll-mcp); both expose the same
    board tools, so only configuration changes.
  - New POWERBOARD_MCP_COMMAND / POWERBOARD_BOARD (legacy POWERSCROLL_* names
    still read; POWERBOARD_* wins). The agent's board MCP gets both
    POWERBOARD_AGENT_NAME and POWERNOTE_AGENT_NAME and is named `powerboard`.
Changelog v1.10.3:
  - spawn_opencode backs off 60 s, then 120 s, after "Rate limit exceeded" (was 5 s, 10 s).

Changelog v1.10.2:
  - spawn_opencode retries "Upstream request failed: Endpoint is unavailable".

Changelog v1.10.1:
  - spawn_opencode exposes working_dir (one git worktree per agent task).

Changelog v1.10.0:
  - spawn_opencode: OpenCode CLI headless (free DeepSeek V4.1 Flash / GLM 5.3
    Flash and any OpenCode model), retries dropped free-endpoint connections.
  - PowerBoard board reporting: each OpenCode agent gets a card on the owner's
    open board (created/closed by PowerSpawn) plus the powerboard MCP under its
    own name for live checklist ticks and notes.

Changelog v1.9.0:
  - Model refresh (Oct 2026): Claude Fable 5.1 / Opus 5.5 / Sonnet 5.5;
    Codex GPT-6 Astra / Sol / Luna (sol = gpt-6.1-sol; no model -> Codex's own default; retired gpt-5.4/5.3/5.2/5.1
    ids dropped); Copilot default claude-opus-5.5; Grok CLI default grok-4.6
    (+ grok-4.7); Grok API default grok-4.7 (+ grok-build-0.1); Gemini 3.8 Flash
    as gemini-flash; Mistral Large 4 / Medium 3.5 / Small 4 pinned ids.

Changelog v1.8.1:
  - Codex models: GPT-5.6 Sol / Terra / Luna (sol, terra, tera, luna aliases).
  - Grok CLI default: Cursor Grok 4.5; legacy build/composer aliases map to 4.5.
  - Unit tests: PowerSpawn import alias + model registry coverage; logger cap test.
  - powerspawn.com: MCP overview section + updated model examples.

Changelog v1.8.0:
  - spawn_grok now drives the Grok CLI (Grok Build) headless — the primary
    Grok path. Models: grok-4.5 (default / Cursor Grok 4.5); legacy build/composer
    aliases map to grok-4.5.
    Prompt goes via --prompt-file (no Windows 8KB CLI limit); force=true
    auto-approves tool executions (edits applied), otherwise plan mode.
  - Legacy x.ai chat-completions path preserved as spawn_grok_api.

Changelog v1.7.1:
  - spawn_claude now defaults dangerously_skip_permissions=True
  - Allows spawned agents to write files, search web, fetch URLs
  - Fixes permission issues from v1.7.0
"""

import asyncio
import inspect
import json
import sys
import threading
from typing import Any

from .agent_manager import agent_manager
from .config import DEFAULT_SPAWN_TIMEOUT, default_spawn_timeout, settings
from .providers import (
    spawn_claude,
    spawn_codex,
    spawn_copilot,
    spawn_grok,
    spawn_grok_api,
    spawn_gemini,
    spawn_gemini_cli,
    spawn_mistral,
    spawn_cursor,
    spawn_opencode,
)
from .providers.availability import verify_providers_availability
from .providers import powerboard
from . import plan_link
from .channel import ChannelError, make_worker, worker_scope
from . import __version__
from .paths import get_workspace_dir
from .sessions import (NATIVE, PRESET_ID, TRANSCRIPT, is_resumable, new_session_id,
                       replay_prompt, session_store)

# Ensure UTF-8 encoding on Windows
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    sys.stderr.reconfigure(encoding='utf-8', errors='replace')

SERVER_VERSION = __version__

try:
    from mcp.server import Server
    from mcp.server.stdio import stdio_server
    from mcp.types import Tool, TextContent
    from mcp.server.models import InitializationOptions
    from mcp.server.lowlevel import NotificationOptions
except ImportError:
    print("ERROR: MCP SDK not installed. Run: pip install mcp", file=sys.stderr)
    sys.exit(1)

INSTRUCTIONS = """\
PowerSpawn spawns CLI coding agents (Claude, Codex, Copilot, Cursor, Gemini CLI, Grok, OpenCode)
and API agents (Grok API, Gemini, Mistral) as workers, and logs every spawn and result to IAC.md.

- spawn_* returns an agent_id at once; the worker runs in the background. Collect it with
  result(agent_id), list, or wait_for_agents. Check the work yourself: a worker's report is a claim.
- The prompt is the worker's whole context: paste the task, the files it may touch, how to check
  its work, and the report you want back.
- Every spawn gets a unique agent name (pass `name`, or get a generated one like codex-3f9a),
  shown in the spawn response, list, result and IAC.md.
- Agents are resumable: resume(agent_id, prompt) sends a finished agent a new message in the
  same conversation (its CLI's own session: Claude, Codex, Copilot, Cursor, Gemini CLI, Grok,
  OpenCode; API agents get their earlier turns replayed). The agent keeps its agent_id, name,
  working_dir and channel, so you don't need to keep a worker alive polling a channel to ask a
  follow-up. Resume works after PowerSpawn restarts (state in .powerspawn/sessions.json);
  `agent_id` also accepts the agent's name.

Channels (optional; need PowerChannel in the Python that runs PowerSpawn:
  uvx --from "powerspawn[channel]" powerspawn, pipx inject powerspawn powerchannel, or
  <that python> -m pip install powerchannel; the spawn error names that Python)
- Without `channel` a worker joins no channel. channel="<name>" (e.g. "release") puts it on a
  shared feature channel; channel="dedicated" gives it its own channel, dm-<worker name>.
- With a channel, the worker gets the PowerChannel tools for that run and a short brief: read
  once, post results and questions there, start questions with "@coordinator:", wait for answers
  with read(wait_seconds=...). PowerSpawn posts started / finished / failed / timed out there as
  "powerspawn", and mirrors the worker's conversation into its IAC.md entry.
- To watch and answer, use your own PowerChannel tools under a name of your own (not
  "powerspawn"; call `channels` first and pick names, yours and the workers', not active there):
  read(me=<you>, channel=<channel>, wait_seconds=600), then
  post(me=<you>, channel=<channel>, message="@<worker name>: ..."). Use a shorter wait if your
  app stops tool calls sooner (Cursor: 50, Gemini CLI: 540; Codex needs tool_timeout_sec=43200).
  While a channel worker runs, wait with read, not wait_for_agents, or its questions go unanswered.
  In an interactive session with PowerChannel 0.6+, you can instead call standby(me, channel) and
  end your turn: the next message on the channel wakes you.
- Spawns have no time limit by default; pass timeout=<seconds> (or set POWERSPAWN_TIMEOUT) to
  have PowerSpawn kill a run after that long. A worker with no limit waits up to 12 h for one
  answer; with a timeout it waits about (timeout - 120) / 2 seconds, at least 60. The spawn
  response shows it as worker_waits_up_to_seconds. With several workers, answer within the
  smallest of their budgets.
- Channels work for spawn_claude, spawn_codex, spawn_copilot, spawn_cursor, spawn_gemini_cli
  and spawn_opencode. spawn_grok and the API agents return an error if given a channel.
- Full guide: https://github.com/CynaCons/powerspawn/blob/main/docs/powerchannel.md

Agent Board (optional)
- Pass board_port=41777 (a PowerScroll notebook's Agent Board) or 41778 (standalone PowerBoard),
  and/or board="<board title>", to any spawn_*: PowerSpawn puts the worker's card in doing when
  it starts and closes it with the result (done, or waiting on failure). Board trouble never
  fails a spawn; result shows board_card, or board_warning with the reason.
"""

server = Server("powerspawn", instructions=INSTRUCTIONS)

# Spawn tools whose CLI can take the PowerChannel MCP server for one run.
CHANNEL_TOOLS = {"spawn_claude", "spawn_codex", "spawn_copilot", "spawn_cursor",
                 "spawn_gemini_cli", "spawn_opencode"}

NAME_SCHEMA = {
    "type": "string",
    "description": ("Unique agent name for this worker: its name on PowerChannel and in list, result and "
                    "IAC.md. 1-64 lowercase letters, digits, '.', '_' or '-', starting with a letter or digit; "
                    "'human' and 'powerspawn' are reserved; must differ from every running worker's name. "
                    "Default: generated as <cli>-<4 hex>, e.g. codex-3f9a."),
}
CHANNEL_SCHEMA = {
    "type": "string",
    "description": ("PowerChannel channel for this worker (needs PowerChannel installed). Omit it and the worker "
                    "joins no channel. A channel name such as 'release': the worker joins that shared feature "
                    "channel. 'dedicated': the worker gets a channel of its own, named dm-<name>. With a channel, "
                    "the worker gets the PowerChannel tools for this run and a brief with its name and channel, "
                    "and PowerSpawn posts started / finished / failed / timed out there as 'powerspawn'. Watch "
                    "and answer with your own PowerChannel read and post."),
}


BOARD_SCHEMA = {
    "type": "string",
    "description": ("Agent Board to report this worker on: board id or title (default: POWERBOARD_BOARD, "
                    "else the first board). Given (or with board_port), PowerSpawn creates the worker's card "
                    "in doing when it starts, and closes it with the result (done) or moves it to waiting "
                    "on failure."),
}
BOARD_PORT_SCHEMA = {
    "type": "integer",
    "minimum": 1,
    "maximum": 65535,
    "description": ("Agent bridge port of the app that shows the board: 41777 = a PowerScroll notebook's "
                    "Agent Board, 41778 = standalone PowerBoard (default: POWERSPAWN_BOARD_PORT). Given, "
                    "the worker's start and finish are reported on that board."),
}
PLAN_SCHEMAS = {
    "plan": {"type": "string", "description": (
        "PowerPlan plan file this worker works on (e.g. plans/pln_x.md). The worker is told its plan, "
        "iteration and task; with plan_task, PowerSpawn ticks that task when the worker succeeds. "
        "Needs powerplan (pip install powerplan-mcp).")},
    "plan_iteration": {"type": "string", "description": "Iteration version in the plan (default: its current iteration)."},
    "plan_task": {"type": ["integer", "string"], "description": "The worker's task: 1-based index in the iteration, or its text."},
    "board_card": {"type": ["integer", "string"], "description": (
        "Number of an existing card (e.g. from kickoff_plan) the worker takes over instead of a new one: "
        "PowerSpawn claims it, moves it to doing, and closes it with the result.")},
}


EFFORT_DESCRIPTION = (
    "Reasoning effort. Omit for the provider's default. Which levels work depends on the model; "
    "an unsupported one is refused before the agent starts.")


def _registry_key(agent_type: str) -> str:
    """The provider's key in models.json."""
    return agent_type.replace("_", "-")


def _effort_error(agent_type: str, model: str | None, effort) -> str | None:
    """Why `effort` can't be used with `model`, or None when it can."""
    provider = _registry_key(agent_type)
    levels = settings.effort_levels(provider, model)
    if effort in levels:
        return None
    if model or provider != "codex":
        name = f"model {settings.get_model_alias(provider, model)}"
    else:
        name = "the account's default model"
    error = (f"{agent_type}: {name} does not support effort {effort!r}; supported levels: "
             f"{', '.join(levels) or 'none'}")
    if provider == "cursor":
        error += (". Cursor has no effort setting: choose a model name that contains the level, "
                  "or one with variants in models.json")
    return error


def _with_channel_args(tools: list) -> list:
    """Add `name`, `board`, `board_port` and `effort` to every spawn tool and
    `channel` to those whose CLI supports it."""
    for tool in tools:
        if not tool.name.startswith("spawn_"):
            continue
        props = tool.inputSchema.setdefault("properties", {})
        props["name"] = dict(NAME_SCHEMA)
        if tool.name in CHANNEL_TOOLS:
            props["channel"] = dict(CHANNEL_SCHEMA)
        props.setdefault("board", dict(BOARD_SCHEMA))
        props["board_port"] = dict(BOARD_PORT_SCHEMA)
        for k, v in PLAN_SCHEMAS.items():
            props[k] = dict(v)
        props["effort"] = {"type": "string", "description": EFFORT_DESCRIPTION}
        levels = settings.provider_effort_levels(_registry_key(tool.name[len("spawn_"):]))
        if levels:
            props["effort"]["enum"] = levels
    return tools

# =============================================================================
# TOOL DEFINITIONS
# =============================================================================

# The kill timer every CLI spawn takes (spawn_claude, spawn_codex, ...).
TIMEOUT_SCHEMA = {
    "type": "integer",
    "default": DEFAULT_SPAWN_TIMEOUT,
    "minimum": 0,
    "description": ("Seconds before PowerSpawn kills the worker's process tree. 0 = no limit. "
                    "Omitted: POWERSPAWN_TIMEOUT if set, else no limit."),
}

# Agent types whose `timeout` is the CLI kill timer (the API agents' timeout is an
# HTTP client timeout and keeps its own default).
CLI_AGENTS = frozenset({"claude", "codex", "copilot", "gemini_cli", "cursor", "opencode", "grok"})

# agent_type -> spawn function (resume looks the agent's provider up here).
SPAWN_FUNCS = {
    "claude": spawn_claude, "codex": spawn_codex, "copilot": spawn_copilot,
    "gemini_cli": spawn_gemini_cli, "cursor": spawn_cursor, "opencode": spawn_opencode,
    "grok": spawn_grok, "grok_api": spawn_grok_api, "gemini": spawn_gemini,
    "mistral": spawn_mistral,
}
# Spawn options a resumed turn reuses (permissions and modes the agent was spawned with).
RESUME_OPTIONS = ("dangerously_skip_permissions", "force", "yolo", "system_prompt", "board", "board_port",
                  "plan", "plan_iteration", "plan_task", "effort")
# Of those, the ones handle_spawn takes for every agent (not spawn function parameters).
SPAWN_LEVEL_OPTIONS = ("board", "board_port", "plan", "plan_iteration", "plan_task")

@server.list_tools()
async def list_tools() -> list[Tool]:
    return _with_channel_args([
        Tool(
            name="spawn_claude",
            description="Spawn Claude CLI agent. Context: AGENTS.md (injected as the shared worker briefing) + CLAUDE.md (CLI auto-load).",
            inputSchema={
                "type": "object",
                "required": ["prompt"],
                "properties": {
                    "prompt": {"type": "string"},
                    "model": {"type": "string", "enum": settings.get_model_list("claude")},
                    "timeout": TIMEOUT_SCHEMA,
                    "working_dir": {"type": "string", "description": "Directory the agent works in, e.g. a git worktree per task (default: the workspace)."},
                    "dangerously_skip_permissions": {
                        "type": "boolean",
                        "default": True,
                        "description": "Bypass permission checks (allows spawned agents to write files, search web, etc.)"
                    }
                }
            }
        ),
        Tool(
            name="spawn_codex",
            description="Spawn Codex CLI agent (GPT-6.3 Astra, GPT-6.2 Sol, GPT-6.1 Terra, GPT-6 Luna; older GPT-6/5.6 ids by full name). Context: AGENTS.md.",
            inputSchema={
                "type": "object",
                "required": ["prompt"],
                "properties": {
                    "prompt": {"type": "string"},
                    "model": {"type": "string", "enum": settings.get_model_list("codex")},
                    "timeout": TIMEOUT_SCHEMA,
                    "working_dir": {"type": "string", "description": "Directory the agent works in, e.g. a git worktree per task (default: the workspace)."}
                }
            }
        ),
        Tool(
            name="spawn_copilot",
            description="Spawn GitHub Copilot CLI agent. Context: AGENTS.md.",
            inputSchema={
                "type": "object",
                "required": ["prompt"],
                "properties": {
                    "prompt": {"type": "string"},
                    "model": {"type": "string", "enum": settings.get_model_list("copilot")},
                    "timeout": TIMEOUT_SCHEMA,
                    "working_dir": {"type": "string", "description": "Directory the agent works in, e.g. a git worktree per task (default: the workspace)."}
                }
            }
        ),
        Tool(
            name="spawn_gemini_cli",
            description="Spawn Gemini CLI agent (requires 'gemini' in PATH and a Gemini API key; Gemini 4 Carbon/Neon/Hydrogen).",
            inputSchema={
                "type": "object",
                "required": ["prompt"],
                "properties": {
                    "prompt": {"type": "string"},
                    "model": {"type": "string", "enum": settings.get_model_list("gemini-cli")},
                    "timeout": TIMEOUT_SCHEMA,
                    "working_dir": {"type": "string", "description": "Directory the agent works in, e.g. a git worktree per task (default: the workspace)."},
                    "yolo": {"type": "boolean", "default": False, "description": "Auto-approve all actions (YOLO mode)."}
                }
            }
        ),
        Tool(
            name="spawn_cursor",
            description="Spawn Cursor CLI agent (requires 'cursor-agent' in PATH + CURSOR_API_KEY).",
            inputSchema={
                "type": "object",
                "required": ["prompt"],
                "properties": {
                    "prompt": {"type": "string"},
                    "model": {"type": "string", "enum": settings.get_model_list("cursor")},
                    "timeout": TIMEOUT_SCHEMA,
                    "working_dir": {"type": "string", "description": "Directory the agent works in, e.g. a git worktree per task (default: the workspace)."},
                    "force": {"type": "boolean", "default": False, "description": "Apply file changes directly (--force)."}
                }
            }
        ),
        Tool(
            name="spawn_opencode",
            description=("Spawn OpenCode CLI agent (free models: deepseek = DeepSeek V4.1 Flash, glm = GLM 5.3 Flash). "
                         "Edits files, runs commands. Context: AGENTS.md. Reports live to the owner's PowerBoard: "
                         "PowerSpawn creates the agent's card (doing), the agent adds steps/ticks/notes via the powerboard MCP, "
                         "and the card is closed with the result (done) or moved to waiting on failure."),
            inputSchema={
                "type": "object",
                "required": ["prompt"],
                "properties": {
                    "prompt": {"type": "string"},
                    "model": {"type": "string", "description": "Alias (" + ", ".join(settings.get_model_list("opencode")) + ") or any OpenCode provider/model id."},
                    "timeout": TIMEOUT_SCHEMA,
                    "agent_name": {"type": "string", "description": "Older name for `name` (the agent's name on the board and on PowerChannel); `name` wins when both are given."},
                    "task_summary": {"type": "string", "description": "Card title (default: first line of the prompt)."},
                    "board": {"type": "string", "description": "Board id or title (default: POWERBOARD_BOARD, else POWERSCROLL_BOARD, else the first board)."},
                    "working_dir": {"type": "string", "description": "Directory the agent works in, e.g. a git worktree per task (default: the workspace)."}
                }
            }
        ),
        Tool(
            name="spawn_grok",
            description="Spawn Grok CLI agent (Grok Build, requires 'grok' on PATH + grok login). Headless single-turn; edits land on disk (force=true, the default); force=false runs in plan mode (proposes, no writes). No `channel`: the Grok CLI has no per-run MCP option in headless mode.",
            inputSchema={
                "type": "object",
                "required": ["prompt"],
                "properties": {
                    "prompt": {"type": "string"},
                    "model": {"type": "string", "enum": settings.get_model_list("grok")},
                    "force": {"type": "boolean", "default": True, "description": "Auto-approve all tool executions so edits land on disk (--always-approve). false = plan mode: it only proposes."},
                    "timeout": TIMEOUT_SCHEMA,
                    "working_dir": {"type": "string", "description": "Directory the agent works in, e.g. a git worktree per task (default: the workspace)."},
                    "system_prompt": {"type": "string", "description": "Extra rules appended to the agent's system prompt (--rules)."}
                }
            }
        ),
        Tool(
            name="spawn_grok_api",
            description="Spawn Grok agent via x.ai API (legacy text-only fallback). Needs XAI_API_KEY.",
            inputSchema={
                "type": "object",
                "required": ["prompt"],
                "properties": {
                    "prompt": {"type": "string"},
                    "model": {"type": "string", "enum": settings.get_model_list("grok-api")},
                    "system_prompt": {"type": "string"}
                }
            }
        ),
        Tool(
            name="spawn_gemini",
            description="Spawn Gemini agent via API. Needs GEMINI_API_KEY.",
            inputSchema={
                "type": "object",
                "required": ["prompt"],
                "properties": {
                    "prompt": {"type": "string"},
                    "model": {"type": "string", "enum": settings.get_model_list("gemini")},
                    "system_prompt": {"type": "string"}
                }
            }
        ),
        Tool(
            name="spawn_mistral",
            description="Spawn Mistral agent via API. Needs MISTRAL_API_KEY.",
            inputSchema={
                "type": "object",
                "required": ["prompt"],
                "properties": {
                    "prompt": {"type": "string"},
                    "model": {"type": "string", "enum": settings.get_model_list("mistral")},
                    "system_prompt": {"type": "string"}
                }
            }
        ),
        Tool(
            name="kickoff_plan",
            description=(
                "Kick off a PowerPlan iteration onto an Agent Board: one card per task (title = task, "
                "labels = iteration version + work package + 'plan', checklist = its subtasks, assignee = "
                "the task's [agent: x] tag or the plan's **Agent:**). Ticked tasks go to Done, 'Owner "
                "request' tasks wait on the owner, the rest go to To do. Each card's description links it "
                "to its task, so running it again only adds what is missing. Returns the cards and a "
                "spawn_* call per To do card (plan, plan_task, board_card filled in)."),
            inputSchema={"type": "object", "required": ["plan"], "properties": {
                "plan": {"type": "string", "description": "Plan file (pln_*.md or PLAN.md)."},
                "plan_iteration": {"type": "string", "description": "Iteration version (default: the current one)."},
                "board": {"type": "string", "description": "Board id or title (default: the first board)."},
                "board_port": dict(BOARD_PORT_SCHEMA),
                "dry_run": {"type": "boolean", "description": "Show the cards without creating them."},
            }},
        ),
        Tool(
            name="sync_plan",
            description=(
                "Reconcile a kicked-off iteration with its board: a card in Done ticks its plan task "
                "(through powerplan, with the card's assignee as the agent tag), and a ticked task moves "
                "its card to Done. Returns what changed and each linked card's column."),
            inputSchema={"type": "object", "required": ["plan"], "properties": {
                "plan": {"type": "string"},
                "plan_iteration": {"type": "string"},
                "board": {"type": "string"},
                "board_port": dict(BOARD_PORT_SCHEMA),
            }},
        ),
        Tool(
            name="resume",
            description=("Send a finished agent a new prompt in the same conversation (its CLI session), "
                         "keeping its agent_id, name, working_dir, model and channel. Returns at once like "
                         "spawn_*; collect with result(agent_id). Works for every spawn_* agent, also after "
                         "PowerSpawn restarted. Refused while the agent is still running."),
            inputSchema={
                "type": "object",
                "required": ["agent_id", "prompt"],
                "properties": {
                    "agent_id": {"type": "string", "description": "The agent_id a spawn_* returned, or the agent's name."},
                    "prompt": {"type": "string", "description": "The next message to the agent. It remembers the earlier turns."},
                    "timeout": TIMEOUT_SCHEMA,
                    "model": {"type": "string", "description": "Model for this turn (default: the agent's model). CLI support varies."},
                    "channel": {"type": "string", "description": "PowerChannel channel for this turn (default: the agent's channel; \"none\" for no channel)."},
                    "effort": {"type": "string", "description": "Reasoning effort for this turn and later ones (default: the agent's). Which levels work depends on the model."},
                },
            },
        ),
        Tool(
            name="terminate_agent",
            description=("Stop a running agent now: kill its CLI process tree and record it as terminated "
                         "(result shows status \"terminated\"). Its Agent Board card closes as failed. A CLI "
                         "agent with a saved session can be resumed later. agent_id \"all\" stops every running agent; "
                         "agent_ids stops several in one call."),
            inputSchema={
                "type": "object",
                "properties": {
                    "agent_id": {"type": "string", "description": "The agent_id a spawn_* or resume returned, the agent's name, or \"all\"."},
                    "agent_ids": {"type": "array", "items": {"type": "string"}, "minItems": 1,
                                  "description": "Several agent ids or names, stopped in one call. Use instead of agent_id; ones not running come back in not_running."},
                    "reason": {"type": "string", "description": "Recorded as the result's error (default: \"terminated\")."},
                },
            },
        ),
        Tool(
            name="list",
            description="List running agents (id, seconds, type, name, channel), the last completed ones and the most recent resumable agents.",
            inputSchema={"type": "object", "properties": {}}
        ),
        Tool(
            name="result",
            description=("Get an agent's result, with its name and channel. To check several agents in ONE "
                         "call pass agent_ids (up to 50) instead: returns {results, counts}, one entry per id "
                         "(finished, running or not_found) and how many are in each status."),
            inputSchema={
                "type": "object",
                "properties": {
                    "agent_id": {"type": "string"},
                    "agent_ids": {"type": "array", "items": {"type": "string"}, "minItems": 1, "maxItems": 50,
                                  "description": "Several agent ids, read in one call. Use instead of agent_id."},
                }
            }
        ),
        Tool(
            name="wait_for_agents",
            description="Block until all agents complete.",
            inputSchema={
                "type": "object",
                "properties": {
                    "timeout": {"type": "integer", "default": 300}
                }
            }
        ),
        Tool(
            name="verify_providers_availability",
            description="Check which spawn_* providers can run here (CLI on PATH, API key set), with install links for missing ones.",
            inputSchema={"type": "object", "properties": {}}
        )
    ])

# =============================================================================
# TOOL HANDLERS
# =============================================================================

@server.call_tool()
async def call_tool(name: str, arguments: dict[str, Any]) -> list[TextContent]:
    try:
        if name == "spawn_claude":
            return await handle_spawn(arguments, "claude", spawn_claude)
        elif name == "spawn_codex":
            return await handle_spawn(arguments, "codex", spawn_codex)
        elif name == "spawn_copilot":
            return await handle_spawn(arguments, "copilot", spawn_copilot)
        elif name == "spawn_gemini_cli":
            return await handle_spawn(arguments, "gemini_cli", spawn_gemini_cli)
        elif name == "spawn_cursor":
            return await handle_spawn(arguments, "cursor", spawn_cursor)
        elif name == "spawn_opencode":
            return await handle_spawn(arguments, "opencode", spawn_opencode)
        elif name == "spawn_grok":
            return await handle_spawn(arguments, "grok", spawn_grok)
        elif name == "spawn_grok_api":
            return await handle_spawn(arguments, "grok_api", spawn_grok_api)
        elif name == "spawn_gemini":
            return await handle_spawn(arguments, "gemini", spawn_gemini)
        elif name == "spawn_mistral":
            return await handle_spawn(arguments, "mistral", spawn_mistral)
        elif name in ("kickoff_plan", "sync_plan"):
            return await handle_plan_tool(name, arguments)
        elif name == "resume":
            return await handle_resume(arguments)
        elif name == "terminate_agent":
            return await handle_terminate(arguments)
        elif name == "list":
            return await handle_list()
        elif name == "result":
            return await handle_result(arguments)
        elif name == "wait_for_agents":
            return await handle_wait_for_agents(arguments)
        elif name == "verify_providers_availability":
            return [TextContent(type="text", text=json.dumps(verify_providers_availability(), indent=2))]
        else:
            return [TextContent(type="text", text=json.dumps({"error": f"Unknown tool: {name}"}))]
    except Exception as e:
        return [TextContent(type="text", text=json.dumps({
            "success": False,
            "error": str(e),
            "error_type": type(e).__name__
        }, indent=2))]

def _default_timeout(spawn_func) -> Any:
    param = inspect.signature(spawn_func).parameters.get("timeout")
    return param.default if param is not None else None


async def handle_spawn(args: dict, agent_type: str, spawn_func,
                       resume_from: dict | None = None,
                       warning: str | None = None) -> list[TextContent]:
    """Generic handler for all spawn functions.

    `resume_from` is a session record (sessions.py): the run continues that agent's
    conversation under its agent_id instead of starting a new agent. `warning` is
    passed on in the response.
    """
    args = dict(args)
    prompt = args["prompt"]
    model = args.get("model")
    name = args.pop("name", None)
    channel = args.pop("channel", None)
    board = args.pop("board", None) if agent_type != "opencode" else args.get("board")
    port_arg = args.pop("board_port", None)
    plan_arg = args.pop("plan", None)
    plan_iter_arg = args.pop("plan_iteration", None)
    plan_task_arg = args.pop("plan_task", None)
    card_arg = args.pop("board_card", None)
    # Checked first: nothing is registered, carded or started for a level the model lacks.
    effort = args.pop("effort", None) or None
    if effort:
        error = _effort_error(agent_type, model, effort)
        if error:
            return _error(error, "EffortError")
        args["effort"] = effort
    plan_it = plan_task = None
    if plan_arg:
        try:
            plan_it = plan_link.read_iteration(plan_arg, plan_iter_arg)
            if plan_task_arg not in (None, ""):
                plan_task = plan_link.find_task(plan_it, plan_task_arg)
        except plan_link.PlanLinkError as e:
            return [TextContent(type="text", text=json.dumps({
                "success": False, "error": str(e), "error_type": "PlanError"}, indent=2))]
    card_num = None
    if card_arg not in (None, ""):
        try:
            card_num = int(str(card_arg).strip().lstrip("#"))
        except ValueError:
            return [TextContent(type="text", text=json.dumps({
                "success": False, "error": f"board_card must be a card number, got {card_arg!r}",
                "error_type": "BoardError"}, indent=2))]
    if agent_type == "opencode":
        name = name or args.get("agent_name")
    try:
        port = powerboard.board_port(port_arg)
    except ValueError as e:
        return [TextContent(type="text", text=json.dumps({
            "success": False, "error": str(e), "error_type": "BoardError"}, indent=2))]
    if agent_type == "opencode" and port is not None:
        args["board_port"] = port

    # The worker's unique name and optional PowerChannel channel. Errors here are
    # the coordinator's to fix, so they come back before anything starts.
    # The kill timer: an explicit timeout wins (0 = no limit); otherwise a CLI agent
    # gets POWERSPAWN_TIMEOUT or DEFAULT_SPAWN_TIMEOUT.
    if args.get("timeout") is None:
        args.pop("timeout", None)
        if agent_type in CLI_AGENTS:
            args["timeout"] = default_spawn_timeout()
    timeout = args["timeout"] if "timeout" in args else _default_timeout(spawn_func)

    try:
        worker = make_worker(
            agent_type, name=name, channel=channel,
            timeout=timeout or None,
            task=prompt, names_in_use=agent_manager.names_in_use(),
        )
    except ChannelError as e:
        return [TextContent(type="text", text=json.dumps({
            "success": False, "error": str(e), "error_type": "ChannelError"}, indent=2))]

    if agent_type == "opencode":
        args["agent_name"] = worker.name

    # Resumable agents: a session id the CLI can continue (sessions.py).
    params = inspect.signature(spawn_func).parameters
    if resume_from is not None:
        if agent_type in NATIVE:
            args["session_id"] = resume_from["session_id"]
            args["resume"] = True
        elif agent_type in TRANSCRIPT:
            args["prompt"] = replay_prompt(resume_from, prompt)
    elif agent_type in PRESET_ID and "session_id" in params:
        args["session_id"] = new_session_id()
    if "working_dir" in params and not args.get("working_dir"):
        args["working_dir"] = str(get_workspace_dir())  # recorded, so a resume runs in the same place

    if plan_it is not None:
        args["prompt"] = plan_link.agent_brief(plan_it, plan_task, card_num) + args["prompt"]
    if worker.channel:
        args["prompt"] = worker.brief() + args["prompt"]
        params = inspect.signature(spawn_func).parameters
        if "task_summary" in params and not args.get("task_summary") and worker.task:
            args["task_summary"] = worker.task  # IAC.md title: the task, not the brief

    # Register intent to start (a resumed agent keeps its agent_id)
    try:
        agent_id = agent_manager.register_start(
            agent_type, model or (resume_from or {}).get("model") or "default", prompt,
            name=worker.name, channel=worker.channel,
            agent_id=resume_from["agent_id"] if resume_from else None, effort=effort)
    except ValueError as e:
        return [TextContent(type="text", text=json.dumps({
            "success": False, "error": str(e), "error_type": "AgentRunning"}, indent=2))]
    options = {k: args[k] for k in RESUME_OPTIONS if k in args}
    options["effort"] = effort  # None too, so a dropped level does not stay saved
    if board:
        options["board"] = board
    if port is not None:
        options["board_port"] = port
    if plan_it is not None:
        options["plan"] = str(plan_it.path)
        options["plan_iteration"] = plan_it.version
        if plan_task is not None:
            options["plan_task"] = plan_task.index

    def remember(result) -> dict:
        """Save the agent's session for resume; return the fields result() shows."""
        session_id = getattr(result, "session_id", None) or args.get("session_id")
        try:
            rec = session_store.record(
                agent_id, agent_type=agent_type, session_id=session_id, name=worker.name,
                working_dir=args.get("working_dir"), model=model,
                channel=worker.channel, prompt=prompt, reply=getattr(result, "text", "") or "",
                options=options)
        except OSError as e:  # a read-only workspace must not fail the run
            return {"session_id": session_id, "resumable": False,
                    "resume_warning": f"could not save the session: {e}"}
        return {"session_id": session_id, "resumable": is_resumable(rec), "turn": rec.get("turns", 1)}

    # Every spawn but OpenCode (which runs its own, richer board card) reports its
    # start and finish to the Agent Board when the coordinator names one.
    report_board = agent_type != "opencode" and (powerboard.wants_report(board, port) or card_num is not None)

    def run_wrapper():
        report = None
        if report_board:
            title = plan_task.text if plan_task is not None else next(
                (l.strip("# ").strip() for l in prompt.splitlines() if l.strip()), "task")
            labels = [agent_type] + ([str(model)[:40]] if model else [])
            if plan_it is not None:
                labels += [plan_it.version] + ([plan_it.wp] if plan_it.wp else []) + ["plan"]
            desc = prompt[:1500]
            if plan_task is not None:
                desc += "\n\n" + plan_link.marker(plan_it.path, plan_it.version, plan_task.index)
            report = powerboard.SpawnReport(
                powerboard.agent_name(worker.name), title[:120], desc, labels,
                board=board, port=port, existing=card_num)

        def tick_plan(success: bool) -> dict:
            if plan_task is None or not success:
                return {}
            warning = plan_link.tick_task(plan_it.path, plan_it.version, plan_task, worker.name)
            info = {"plan_task": f"{plan_it.version} task {plan_task.index}"}
            if warning:
                info["plan_warning"] = warning
            else:
                info["plan_task_ticked"] = True
            return info

        def close_card(success: bool, summary: str) -> dict:
            if report is None:
                return {}
            warning = report.finish(success, summary)
            info = report.info()
            if warning:
                info["board_warning"] = warning
            return info

        try:
            # The worker belongs to this thread: providers add the PowerChannel MCP
            # server from it; the logger posts started/finished and mirrors to IAC.md.
            with worker_scope(worker):
                result = spawn_func(**args)
            board_info = close_card(result.success, result.text if result.success
                                    else (result.error or result.text))
            board_info.update(tick_plan(result.success))

            # Register completion
            agent_manager.register_complete(agent_id, {
                "success": result.success,
                "result": result.text,
                "cost_usd": result.cost_usd,
                "error": result.error,
                "usage": result.usage,
                **worker.summary(),
                **board_info,
                **remember(result),
            })
        except Exception as e:
            agent_manager.register_complete(agent_id, {
                "success": False,
                "result": "",
                "error": str(e),
                **worker.summary(),
                **close_card(False, str(e)),
                **remember(None),
            })

    # Start background thread
    thread = threading.Thread(target=run_wrapper, daemon=True)
    agent_manager.register_thread(agent_id, thread)
    thread.start()

    response = {
        "agent_id": agent_id,
        "agent_type": agent_type,
        "name": worker.name,
        "channel": worker.channel,
        "status": "running",
        "message": (f"{agent_type} agent {worker.name} resumed (same conversation)." if resume_from
                    else f"{agent_type} agent spawned as {worker.name}."),
        "resume": f'resume(agent_id="{agent_id}", prompt="...") once it has finished',
    }
    if effort:
        response["effort"] = effort
    if warning:
        response["warning"] = warning
    if report_board:
        response["board"] = {"board": board, "board_port": port,
                             "note": "PowerSpawn reports the start and finish on the Agent Board; "
                                     "result shows the card."}
    if worker.channel:
        response["message"] += (f" It is on channel {worker.channel}; PowerSpawn posts its start and "
                                "finish there. Its questions to you start with @coordinator:. Watch with "
                                "read (not wait_for_agents) so you can answer.")
        response["worker_waits_up_to_seconds"] = worker.answer_budget
        response["watch"] = (f'read(me="<your name>", channel="{worker.channel}", wait_seconds=600); '
                             f'answer with post(me="<your name>", channel="{worker.channel}", '
                             f'message="@{worker.name}: ...")')
    return [TextContent(type="text", text=json.dumps(response, indent=2))]

def _error(message: str, error_type: str) -> list[TextContent]:
    return [TextContent(type="text", text=json.dumps(
        {"success": False, "error": message, "error_type": error_type}, indent=2))]


async def handle_plan_tool(name: str, args: dict) -> list[TextContent]:
    try:
        port = powerboard.board_port(args.get("board_port"))
    except ValueError as e:
        return _error(str(e), "BoardError")
    fn = plan_link.kickoff if name == "kickoff_plan" else plan_link.sync
    kw = {"board": args.get("board"), "port": port}
    if name == "kickoff_plan":
        kw["dry_run"] = bool(args.get("dry_run"))
    try:
        out = await asyncio.to_thread(fn, args.get("plan") or "", args.get("plan_iteration"), **kw)
    except plan_link.PlanLinkError as e:
        return _error(str(e), "PlanError")
    except powerboard.BoardError as e:
        return _error(f"Agent Board: {e}", "BoardError")
    return [TextContent(type="text", text=json.dumps({"success": True, **out}, indent=2))]


async def handle_resume(args: dict) -> list[TextContent]:
    """Continue a finished agent's conversation with a new prompt."""
    key = str(args.get("agent_id") or "").strip()
    prompt = args.get("prompt")
    if not key or not prompt:
        return _error("resume needs agent_id (or the agent's name) and prompt", "InvalidArguments")
    rec = session_store.find(key)
    if rec is None:
        return _error(f"no agent {key!r} in {session_store.path} (an agent is resumable once its "
                      "first run has finished)", "NotFound")
    agent_type = rec.get("agent_type")
    spawn_func = SPAWN_FUNCS.get(agent_type)
    if spawn_func is None:
        return _error(f"agent {key!r} has unknown type {agent_type!r}", "NotResumable")
    if agent_manager.is_running(rec["agent_id"]):
        return _error(f"agent {rec['agent_id']} ({rec.get('name')}) is still running; resume it "
                      "after it finishes (result / wait_for_agents)", "AgentRunning")
    if not is_resumable(rec):
        return _error(f"agent {rec['agent_id']} ({rec.get('name')}) has no session to resume: its CLI "
                      "reported no session id (did the first run fail before it started?)", "NotResumable")

    params = inspect.signature(spawn_func).parameters
    spawn_args = {k: v for k, v in (rec.get("options") or {}).items()
                  if k in params or k in SPAWN_LEVEL_OPTIONS}
    spawn_args["prompt"] = prompt
    if args.get("model") or rec.get("model"):
        spawn_args["model"] = args.get("model") or rec.get("model")
    if "working_dir" in params and rec.get("working_dir"):
        spawn_args["working_dir"] = rec["working_dir"]
    if "timeout" in args:
        spawn_args["timeout"] = args["timeout"]
    # Effort: an explicit one wins; else the kept one, unless the model can't take it.
    warning = None
    kept = spawn_args.pop("effort", None)
    if args.get("effort"):
        spawn_args["effort"] = args["effort"]
    elif kept:
        error = _effort_error(agent_type, spawn_args.get("model"), kept)
        if error:
            warning = f"the agent's effort {kept!r} was dropped: {error}"
        else:
            spawn_args["effort"] = kept
    spawn_args["name"] = rec.get("name")
    channel = args.get("channel", rec.get("channel"))
    if channel and str(channel).strip().lower() != "none":
        spawn_args["channel"] = channel
    return await handle_spawn(spawn_args, agent_type, spawn_func, resume_from=rec, warning=warning)


async def handle_terminate(args: dict) -> list[TextContent]:
    """Kill a running agent's processes and record it as terminated."""
    reason = str(args.get("reason") or "terminated")
    keys = args.get("agent_ids")
    if keys is not None:
        if not isinstance(keys, list) or not keys or not all(isinstance(k, str) and k.strip() for k in keys):
            return _error("agent_ids must be a list of agent ids or names", "InvalidArguments")
        running = agent_manager.get_running_list()
        wanted = {k.strip() for k in keys}
        ids = [a["id"] for a in running if wanted & {a.get("id"), a.get("name")}]
        matched = {v for a in running for v in (a.get("id"), a.get("name")) if a["id"] in ids}
        stopped = []
        for agent_id in ids:
            res = await asyncio.to_thread(agent_manager.terminate, agent_id, reason)
            if res is not None:
                stopped.append({"agent_id": agent_id, "name": res.get("name"),
                                "killed_processes": res.get("killed_processes", 0)})
        return [TextContent(type="text", text=json.dumps({
            "success": True, "terminated": stopped, "count": len(stopped),
            "not_running": sorted(wanted - matched)}, indent=2))]
    key = str(args.get("agent_id") or "").strip()
    if not key:
        return _error("terminate_agent needs agent_id (or the agent's name, or \"all\")", "InvalidArguments")
    running = agent_manager.get_running_list()
    if key == "all":
        ids = [a["id"] for a in running]
    else:
        ids = [a["id"] for a in running if key in (a.get("id"), a.get("name"))]
        if not ids:
            done = agent_manager.get_result(key)
            return _error(f"agent {key!r} is not running" + (" (it has finished; see result)" if done else ""),
                          "NotRunning")
    stopped = []
    for agent_id in ids:
        res = await asyncio.to_thread(agent_manager.terminate, agent_id, reason)
        if res is not None:
            stopped.append({"agent_id": agent_id, "name": res.get("name"),
                            "killed_processes": res.get("killed_processes", 0)})
    return [TextContent(type="text", text=json.dumps({
        "success": True, "terminated": stopped, "count": len(stopped)}, indent=2))]


async def handle_list() -> list[TextContent]:
    running = agent_manager.get_running_list()
    recent = agent_manager.get_recent_completed()
    try:
        resumable = [a for a in session_store.list(10) if a["resumable"]]
    except OSError:
        resumable = []
    return [TextContent(type="text", text=json.dumps({
        "running": running,
        "completed": recent,
        "resumable": resumable,
        "tip": "Use wait_for_agents() to block until done; resume(agent_id, prompt) to continue a finished agent"
    }))]

def _result_of(agent_id: str) -> dict:
    """One agent's result, its running state, or not_found."""
    res = agent_manager.get_result(agent_id)
    if res:
        return res
    info = agent_manager.get_running_info(agent_id)
    if info:
        return {
            "agent_id": agent_id,
            "name": info.get("name"),
            "channel": info.get("channel"),
            **({"effort": info["effort"]} if info.get("effort") else {}),
            "status": "running",
            "message": "Agent still running."
        }
    return {"agent_id": agent_id, "status": "not_found", "message": "No agent found with this ID."}


async def handle_result(args: dict) -> list[TextContent]:
    ids = args.get("agent_ids")
    if ids is not None:
        if not isinstance(ids, list) or not ids or len(ids) > 50 or not all(isinstance(i, str) and i for i in ids):
            return _error("agent_ids must be a list of 1 to 50 agent ids", "InvalidArguments")
        results = [_result_of(i) for i in dict.fromkeys(ids)]
        counts: dict = {}
        for r in results:
            status = r.get("status", "unknown")
            counts[status] = counts.get(status, 0) + 1
        return [TextContent(type="text", text=json.dumps(
            {"results": results, "counts": counts}, indent=2, ensure_ascii=False))]
    agent_id = args.get("agent_id")
    if not agent_id:
        return _error("result needs agent_id, or agent_ids for several agents", "InvalidArguments")
    res = _result_of(agent_id)
    if res.get("status") == "not_found":
        res = {"status": "not_found", "message": "No agent found with this ID."}
    return [TextContent(type="text", text=json.dumps(res, indent=2, ensure_ascii=False))]

async def handle_wait_for_agents(args: dict) -> list[TextContent]:
    timeout = args.get("timeout", 300)
    # Blocking wait on threads/events
    result = await asyncio.to_thread(agent_manager.wait_for_all, timeout)
    return [TextContent(type="text", text=json.dumps(result, indent=2, ensure_ascii=False))]

# =============================================================================
# MAIN
# =============================================================================

async def main():
    async with stdio_server() as (read_stream, write_stream):
        init_options = InitializationOptions(
            server_name="powerspawn",
            server_version=SERVER_VERSION,
            instructions=INSTRUCTIONS,
            capabilities=server.get_capabilities(
                notification_options=NotificationOptions(),
                experimental_capabilities={},
            ),
        )
        await server.run(read_stream, write_stream, init_options)

def run() -> None:
    """Console-script entry point (`powerspawn`)."""
    asyncio.run(main())


if __name__ == "__main__":
    run()
