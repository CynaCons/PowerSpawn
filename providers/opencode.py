"""
OpenCode CLI Provider

Runs `opencode run` headless (private server per spawn, permissions
auto-approved) with any OpenCode model, including the free `opencode/*-free`
ones (DeepSeek, GLM, ...).

Every spawn reports to the owner's PowerBoard (see powerboard.py): PowerSpawn
creates and closes the agent's card itself, and the agent gets the powerboard
MCP server, under its own name, to add checklist steps, ticks and notes while
it works. PowerBoard runs standalone (PowerBoard.html, powerboard-mcp) or
embedded in a PowerScroll notebook (powerscroll-mcp); the same tools either way.

Context Handling:
    OpenCode loads AGENTS.md from the project root.
"""

import json
import os
import secrets
import time
from typing import Optional

from ..logger import log_spawn_start, log_spawn_complete, with_effort
from ..config import DEFAULT_SPAWN_TIMEOUT, settings
from ..proc import run_captured
from ..paths import get_workspace_dir
from .types import AgentResult
from . import powerboard
from .. import channel as powerchannel_link

# Free endpoints drop connections or go briefly unavailable under load; such a
# run produces no text.
TRANSIENT_ERRORS = ("socket connection was closed", "Transport:", "ECONNRESET",
                    "rate limit", "overloaded", "503", "502",
                    "Endpoint is unavailable", "Upstream request failed")
MAX_ATTEMPTS = 3
RATE_LIMIT_BACKOFF = 60  # seconds before the first retry after "Rate limit exceeded"; doubles


def session_of(stdout: str) -> Optional[str]:
    """The session id: every `--format json` event carries it as sessionID."""
    for line in stdout.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if isinstance(event, dict) and event.get("sessionID"):
            return str(event["sessionID"])
    return None


def _parse_events(stdout: str) -> tuple[list[str], list[str]]:
    """`--format json` prints one event per line: collect the text parts and the errors."""
    texts, errors = [], []
    for line in stdout.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if event.get("type") == "text":
            text = (event.get("part") or {}).get("text", "")
            if text.strip():
                texts.append(text.strip())
        elif event.get("type") == "error":
            err = event.get("error") or {}
            errors.append(str(err.get("message") or err))
    return texts, errors


def _mcp_config(name: Optional[str], channel: bool = False, port: Optional[int] = None) -> str:
    """OpenCode config with the powerboard MCP server under the agent's name (when `name`)
    and the PowerChannel MCP server (when `channel`)."""
    base = {}
    if os.environ.get("OPENCODE_CONFIG_CONTENT"):
        try:
            base = json.loads(os.environ["OPENCODE_CONFIG_CONTENT"])
        except ValueError:
            base = {}
    if name:
        base.setdefault("mcp", {})["powerboard"] = {
            "type": "local",
            "command": powerboard.server_command(port),
            "environment": {"POWERBOARD_AGENT_NAME": name, "POWERNOTE_AGENT_NAME": name,
                            **powerboard.port_env(port)},
            "enabled": True,
        }
    if channel:
        base.setdefault("mcp", {})[powerchannel_link.SERVER_NAME] = powerchannel_link.opencode_entry()
    return json.dumps(base)


def spawn_opencode(
    prompt: str,
    *,
    model: str = None,
    timeout: int = DEFAULT_SPAWN_TIMEOUT,
    agent_name: Optional[str] = None,
    board: Optional[str] = None,
    board_port: Optional[int] = None,
    task_summary: Optional[str] = None,
    working_dir: Optional[str] = None,
    session_id: Optional[str] = None,
    resume: bool = False,
    effort: Optional[str] = None,
) -> AgentResult:
    """
    Spawn an OpenCode CLI agent that reports to the PowerBoard.

    OpenCode picks the session id (sessionID in its JSON events, returned as
    session_id). resume=True with session_id continues it (--session <id>).

    Args:
        prompt: The task.
        model: Alias from models.json ("deepseek", "glm", ...) or any provider/model id.
        timeout: Seconds before the process tree is killed (0 = no limit).
        agent_name: Name on the board (default: oc-<model>-<4 hex>).
        board: Board id or title (default: POWERBOARD_BOARD, else POWERSCROLL_BOARD, else the first board).
        board_port: Bridge port of the app showing the board (41777 PowerScroll, 41778 PowerBoard;
            default: POWERSPAWN_BOARD_PORT, else the board server's own default).
        task_summary: Card title (default: first line of the prompt).
    """
    start_time = time.time()
    resolved_model = settings.get_model_alias("opencode", model)
    short = resolved_model.split("/")[-1].replace("-free", "").split("-")[0]
    name = powerboard.agent_name(agent_name or f"oc-{short}-{secrets.token_hex(2)}")
    title = (task_summary or next((l.strip("# ").strip() for l in prompt.splitlines() if l.strip()), "task"))[:120]

    spawn_id = log_spawn_start(
        agent="OpenCode",
        model=with_effort(resolved_model, effort),
        prompt=prompt,
        tools=["all"],
        task_summary=task_summary or title,
        agent_type="CLI",
    )

    port = powerboard.board_port(board_port)
    card, board_warning = powerboard.start_card(
        name, title, prompt[:1500], ["opencode", short], board=board, port=port,
    )
    env = {**os.environ, "POWERBOARD_AGENT_NAME": name, "POWERNOTE_AGENT_NAME": name}
    full_prompt = prompt
    worker = powerchannel_link.current_worker()
    has_channel = bool(worker and worker.channel)
    if card or has_channel:
        env["OPENCODE_CONFIG_CONTENT"] = _mcp_config(name if card else None, channel=has_channel, port=port)
    if card:
        full_prompt = powerboard.agent_brief(card) + prompt

    # The effort level is a model variant: provider/model#variant.
    selector = f"{resolved_model.split('#')[0]}#{effort}" if effort else resolved_model
    cmd = ["opencode", "run", "--standalone", "--auto", "--format", "json", "-m", selector]
    if resume and session_id:
        cmd.extend(["--session", session_id])
    cwd = working_dir or str(get_workspace_dir())
    env["PWD"] = cwd  # opencode takes its project dir from PWD when set (Git Bash, POSIX shells)

    texts, errors, error_text, returncode, timed_out = [], [], "", -1, False
    for attempt in range(1, MAX_ATTEMPTS + 1):
        remaining = max(30, int(timeout - (time.time() - start_time))) if timeout else None
        returncode, stdout, error_text, timed_out = run_captured(
            cmd, cwd=cwd, timeout=remaining, stdin_text=full_prompt, env=env,
        )
        texts, errors = _parse_events(stdout)
        session_id = session_of(stdout) or session_id
        transient = not texts and any(t.lower() in e.lower() for e in errors for t in TRANSIENT_ERRORS)
        if timed_out or not transient or attempt == MAX_ATTEMPTS:
            break
        # A rate limit needs minutes, not seconds; a dropped connection retries fast.
        rate_limited = any("rate limit" in e.lower() for e in errors)
        time.sleep(RATE_LIMIT_BACKOFF * 2 ** (attempt - 1) if rate_limited else 5 * attempt)

    duration = time.time() - start_time
    text = "\n\n".join(texts)  # the whole run, for the coordinator
    final_answer = texts[-1] if texts else ""  # the card gets only the final reply
    success =(not timed_out) and returncode == 0 and bool(text) and not (errors and not text)
    error = None
    if not success:
        parts = errors + ([error_text[-1500:]] if error_text else [])
        if timed_out:
            parts.append(f"[powerspawn] opencode timed out after {timeout}s; process tree killed")
        error = "\n".join(parts) or f"Exit code {returncode}"

    if card:
        warn = powerboard.finish_card(card, success, final_answer if success else (error or text), duration)
        board_warning = warn or board_warning
    if board_warning:
        text = f"{text}\n\n[powerspawn] {board_warning}".strip()

    log_spawn_complete(spawn_id, success, text, duration, 0.0, error)
    return AgentResult(
        success=success,
        text=text,
        spawn_id=spawn_id,
        duration_ms=int(duration * 1000),
        error=error,
        model=resolved_model,
        provider="opencode",
        session_id=session_id,
        usage={"agent_name": name, "board_card": card.ref if card else None,
               "board": card.board_title if card else None},
    )
