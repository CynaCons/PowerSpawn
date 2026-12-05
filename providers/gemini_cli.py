"""
Gemini CLI Provider
"""

import subprocess
import time
import sys
from pathlib import Path
from typing import Optional

from ..logger import log_spawn_start, log_spawn_complete
from ..config import DEFAULT_SPAWN_TIMEOUT, settings
from ..proc import run_captured
from .types import AgentResult
from .. import channel as powerchannel_link

IS_WINDOWS = sys.platform == "win32"

from ..paths import get_workspace_dir

def spawn_gemini_cli(
    prompt: str,
    *,
    model: str = None,
    timeout: int = DEFAULT_SPAWN_TIMEOUT,
    task_summary: Optional[str] = None,
    working_dir: Optional[str] = None,
    yolo: bool = False,
    session_id: Optional[str] = None,
    resume: bool = False,
) -> AgentResult:
    """
    Spawn a Gemini CLI agent.
    
    Assumes a 'gemini' executable is available in PATH.
    """
    start_time = time.time()
    resolved_model = settings.get_model_alias("gemini-cli", model)
    
    tools_list = ["all"]
    if yolo:
        tools_list.append("yolo")

    spawn_id = log_spawn_start(
        agent="Gemini",
        model=resolved_model,
        prompt=prompt,
        tools=tools_list,
        task_summary=task_summary,
        agent_type="CLI"
    )
    
    # gemini --model <m> [--yolo], prompt on stdin (non-interactive when stdin isn't a TTY).
    # As a positional argument, a multi-line prompt is cut at its first newline by
    # cmd.exe on Windows, taking every flag after it along.
    cmd = ["gemini"]
    
    # Always use the resolved model (default or user-provided)
    cmd.extend(["--model", resolved_model])
        
    if yolo:
        cmd.append("--yolo")

    # session_id: new run --session-id <uuid> (PowerSpawn picks it); resume=True
    # --resume <uuid> continues that session (sessions are per project: same cwd).
    if session_id:
        cmd.extend(["--resume", session_id] if resume else ["--session-id", session_id])
        
    cwd = working_dir or str(get_workspace_dir())
    
    try:
        # Hardened run: output to temp files (no pipe-EOF drain hang),
        # process-tree kill on timeout. See powerspawn/proc.py.
        # PowerChannel MCP for this run only (GEMINI_CLI_SYSTEM_DEFAULTS_PATH).
        with powerchannel_link.mcp_injection("gemini_cli", cwd) as inj:
            returncode, output_text, error_text, timed_out = run_captured(
                cmd + inj.args, cwd=cwd, timeout=timeout, stdin_text=prompt, env=inj.environ(),
            )

        duration = time.time() - start_time

        if timed_out:
            error_text = (error_text + f"\n[powerspawn] gemini timed out after "
                          f"{timeout}s; process tree killed").strip()

        success = (not timed_out) and returncode == 0 and output_text != ""

        if not success and not output_text:
            error_msg = error_text or f"Exit code {returncode}"
            log_spawn_complete(spawn_id, False, "", duration, 0.0, error_msg)
            return AgentResult(success=False, text="", spawn_id=spawn_id, error=error_msg,
                               session_id=session_id, provider="gemini-cli")
            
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
            provider="gemini-cli"
        )
        
    except Exception as e:
        duration = time.time() - start_time
        log_spawn_complete(spawn_id, False, "", duration, 0.0, str(e))
        return AgentResult(success=False, text="", spawn_id=spawn_id, error=str(e), provider="gemini-cli")