"""
Copilot CLI Provider
"""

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

from ..paths import get_workspace_dir

def spawn_copilot(
    prompt: str,
    *,
    model: str = None,
    timeout: int = DEFAULT_SPAWN_TIMEOUT,
    task_summary: Optional[str] = None,
    working_dir: Optional[str] = None,
    session_id: Optional[str] = None,
    resume: bool = False,
    effort: Optional[str] = None,
) -> AgentResult:
    """
    Spawn a GitHub Copilot CLI agent.
    
    Context Handling:
        Copilot CLI automatically loads AGENTS.md from the project root.
    """
    start_time = time.time()
    resolved_model = settings.get_model_alias("copilot", model)
    
    spawn_id = log_spawn_start(
        agent="Copilot",
        model=with_effort(resolved_model, effort),
        prompt=prompt,
        tools=["all"],
        task_summary=task_summary,
        agent_type="CLI"
    )
    
    # Copilot CLI argument construction
    # NOTE: We pass prompt via stdin instead of -p flag to avoid Windows command line length limits
    cmd = [
        "copilot",
        "-s",                   # Silent (output only response)
        "--allow-all-tools",    # Auto-approve all tools
        "--allow-all-paths",    # Allow access to any path
        # Variadic arg requirement: both tools passed to one flag
        "--allow-tool", "shell", "write",
        "--model", resolved_model,
    ]
    if effort:
        cmd.extend(["--reasoning-effort", effort])
    # session_id: new run --session-id <uuid> (PowerSpawn picks it); resume=True
    # --resume=<uuid> continues that session with this prompt.
    if session_id:
        cmd.append(f"--resume={session_id}" if resume else f"--session-id={session_id}")

    cwd = working_dir or str(get_workspace_dir())

    try:
        # Prompt via stdin (avoids Windows command line length limits). Hardened
        # run: output to temp files, process-tree kill on timeout. See proc.py.
        # PowerChannel MCP for this run only, when the spawn has a channel.
        with powerchannel_link.mcp_injection("copilot", cwd) as inj:
            returncode, output_text, error_text, timed_out = run_captured(
                cmd + inj.args, cwd=cwd, timeout=timeout, stdin_text=prompt, env=inj.environ(),
            )

        duration = time.time() - start_time

        if timed_out:
            error_text = (error_text + f"\n[powerspawn] copilot timed out after "
                          f"{timeout}s; process tree killed").strip()

        success = (not timed_out) and returncode == 0 and output_text != ""

        # If failure with no output, use stderr
        if not success and not output_text:
            error_msg = error_text or f"Exit code {returncode}"
            log_spawn_complete(spawn_id, False, "", duration, 0.0, error_msg)
            return AgentResult(success=False, text="", spawn_id=spawn_id, error=error_msg,
                               session_id=session_id, provider="copilot")
            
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
            provider="copilot"
        )
        
    except Exception as e:
        duration = time.time() - start_time
        log_spawn_complete(spawn_id, False, "", duration, 0.0, str(e))
        return AgentResult(success=False, text="", spawn_id=spawn_id, error=str(e), provider="copilot")
