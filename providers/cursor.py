"""
Cursor CLI Provider

Drives the Cursor CLI agent (`cursor-agent`) in headless/print mode.
Auth is via the CURSOR_API_KEY environment variable (read by the CLI itself),
so no key handling happens here — same as the Gemini CLI provider.
"""

import json
import os
import subprocess
import time
import sys
from pathlib import Path
from typing import Optional

from ..logger import log_spawn_start, log_spawn_complete, with_effort
from ..config import DEFAULT_SPAWN_TIMEOUT, settings
from ..proc import run_captured
from .types import AgentResult
from .. import channel as powerchannel_link

IS_WINDOWS = sys.platform == "win32"

# The Cursor CLI binary. Normally `cursor-agent` (the installer puts it on
# PATH). TEMPORARY SHIM: honor CURSOR_AGENT_BIN so a machine whose install
# isn't on PATH can point at the full path (e.g. an agent.cmd). See TODO.md —
# this override should be removed once installs land cursor-agent on PATH.
CURSOR_BIN = os.environ.get("CURSOR_AGENT_BIN", "cursor-agent")

from ..paths import get_workspace_dir


def parse_cursor_json(stdout: str) -> Optional[dict]:
    """The result object `cursor-agent -p --output-format json` prints:
    {"type": "result", "subtype": "success", "is_error": false, "result": "<text>",
     "session_id": "<chat id>", ...}. None when stdout holds no such object
    (an older CLI or a crash), so the caller falls back to the raw text."""
    text = (stdout or "").strip()
    if not text:
        return None
    for candidate in [text] + [l for l in reversed(text.splitlines()) if l.strip().startswith("{")]:
        try:
            data = json.loads(candidate)
        except ValueError:
            continue
        if isinstance(data, dict) and ("result" in data or "session_id" in data):
            return data
    return None


def spawn_cursor(
    prompt: str,
    *,
    model: str = None,
    timeout: int = DEFAULT_SPAWN_TIMEOUT,
    task_summary: Optional[str] = None,
    working_dir: Optional[str] = None,
    force: bool = False,
    session_id: Optional[str] = None,
    resume: bool = False,
    effort: Optional[str] = None,
) -> AgentResult:
    """
    Spawn a Cursor CLI agent.

    Assumes `cursor-agent` is on PATH and CURSOR_API_KEY is set. Without
    `force`, the agent proposes changes but does not apply them to files.

    The CLI picks the chat id (session_id in its JSON result, returned as
    session_id). resume=True with session_id continues that chat (--resume <id>).
    """
    start_time = time.time()
    resolved_model = settings.get_model_alias("cursor", model)
    if effort:
        # No flag: on Cursor the level is part of the model name (models.json lists which).
        variant = settings.effort_variant("cursor", resolved_model, effort)
        if not variant:
            return AgentResult(success=False, text="", provider="cursor", session_id=session_id,
                               error=f"cursor: no {effort!r} variant listed for model {resolved_model}; "
                                     "choose a model name that contains the level")
        resolved_model = variant

    tools_list = ["all"]
    if force:
        tools_list.append("force")

    spawn_id = log_spawn_start(
        agent="Cursor",
        model=with_effort(resolved_model, effort),
        prompt=prompt,
        tools=tools_list,
        task_summary=task_summary,
        agent_type="CLI"
    )

    # cursor-agent -p --model <m> --output-format json [--force] [--resume <id>], prompt on stdin.
    # (As an argument, a multi-line prompt is cut at its first newline by cmd.exe on
    # Windows, taking every flag after it along, and long prompts hit the 8 KB limit.)
    cmd = [CURSOR_BIN, "-p", "--model", resolved_model, "--output-format", "json"]

    if force:
        cmd.append("--force")
    if resume and session_id:
        cmd.extend(["--resume", session_id])

    cwd = working_dir or str(get_workspace_dir())

    try:
        # Hardened run: output to temp files (no pipe-EOF drain hang),
        # process-tree kill on timeout. See powerspawn/proc.py.
        # PowerChannel MCP for this run only (<cwd>/.cursor/mcp.json + --approve-mcps --trust).
        with powerchannel_link.mcp_injection("cursor", cwd) as inj:
            returncode, output_text, error_text, timed_out = run_captured(
                cmd + inj.args, cwd=cwd, timeout=timeout, stdin_text=prompt, env=inj.environ(),
            )

        duration = time.time() - start_time

        if timed_out:
            error_text = (error_text + f"\n[powerspawn] cursor timed out after "
                          f"{timeout}s; process tree killed").strip()

        data = parse_cursor_json(output_text)
        if data is not None:
            session_id = data.get("session_id") or session_id
            output_text = str(data.get("result") or "")
            if data.get("is_error") or data.get("subtype") not in (None, "success"):
                error_text = (error_text + "\n" + (output_text or "cursor reported an error")).strip()
                returncode = returncode or 1

        success = (not timed_out) and returncode == 0 and output_text != ""

        if not success and not output_text:
            error_msg = error_text or f"Exit code {returncode}"
            log_spawn_complete(spawn_id, False, "", duration, 0.0, error_msg)
            return AgentResult(success=False, text="", spawn_id=spawn_id, error=error_msg,
                               session_id=session_id, provider="cursor")

        log_spawn_complete(
            spawn_id=spawn_id,
            success=success,
            result_text=output_text,
            duration_seconds=duration,
            cost_usd=0.0,
            error=error_text if not success else None
        )

        return AgentResult(
            success=success,
            text=output_text,
            spawn_id=spawn_id,
            duration_ms=int(duration * 1000),
            error=error_text if not success else None,
            model=resolved_model,
            session_id=session_id,
            provider="cursor"
        )

    except Exception as e:
        duration = time.time() - start_time
        log_spawn_complete(spawn_id, False, "", duration, 0.0, str(e))
        return AgentResult(success=False, text="", spawn_id=spawn_id, error=str(e), provider="cursor")
