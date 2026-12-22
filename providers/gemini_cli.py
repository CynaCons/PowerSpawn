"""
Gemini CLI Provider
"""

import contextlib
import json
import subprocess
import threading
import time
import sys
from pathlib import Path
from typing import Iterator, Optional

from ..logger import log_spawn_start, log_spawn_complete, with_effort
from ..config import DEFAULT_SPAWN_TIMEOUT, settings
from ..proc import run_captured
from .types import AgentResult
from .. import channel as powerchannel_link

IS_WINDOWS = sys.platform == "win32"

from ..paths import get_workspace_dir

# <settings.json path> -> {"original": text or None, "aliases": {name: [level, runs]}}
_effort_files: dict = {}
_effort_lock = threading.Lock()


def _read_settings(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8") or "{}") if path.is_file() else {}
    except ValueError:
        raise ValueError(f"{path} isn't plain JSON; fix it or spawn without `effort`")


def _write_settings(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


@contextlib.contextmanager
def _effort_settings(cwd: str, model: str, effort: Optional[str]) -> Iterator[None]:
    """Set the thinking level for one run in <cwd>/.gemini/settings.json, then undo it.

    Gemini CLI has no flag for it. A temporary file named by
    GEMINI_CLI_SYSTEM_(DEFAULTS|SETTINGS)_PATH does not work: the CLI skips
    system files that root does not own. So this adds a model config alias to the
    project settings, which the CLI reads in a trusted folder (and it does not run
    headless in an untrusted one). Runs in one folder share the entry; a second
    level for the same model is refused while the first is running.
    """
    if not effort:
        yield
        return
    if Path(cwd).resolve() == Path.home().resolve():
        raise ValueError("Gemini CLI reads no project settings in the home folder; "
                         "set working_dir to use `effort`")
    path = Path(cwd).resolve() / ".gemini" / "settings.json"
    names = [model]
    if model == "gemini-3.1-pro-preview":  # what the CLI may run it as with an API key
        names.append(model + "-customtools")
    with _effort_lock:
        state = _effort_files.get(str(path)) or {
            "original": path.read_text(encoding="utf-8") if path.is_file() else None, "aliases": {}}
        level, runs = state["aliases"].get(model, (effort, 0))
        if level != effort:
            raise ValueError(f"another Gemini CLI agent is running {model} at effort {level} in {cwd}; "
                             "wait for it or use another working_dir")
        data = _read_settings(path)
        aliases = data.setdefault("modelConfigs", {}).setdefault("customAliases", {})
        for name in names:
            aliases[name] = {"extends": "chat-base-3", "modelConfig": {
                "model": name,
                "generateContentConfig": {"thinkingConfig": {"thinkingLevel": effort.upper()}}}}
        _write_settings(path, data)
        state["aliases"][model] = (effort, runs + 1)
        _effort_files[str(path)] = state
    try:
        yield
    finally:
        with _effort_lock:
            _drop_effort(path, model, names)


def _drop_effort(path: Path, model: str, names: list) -> None:
    """Put back what the user had under `names`, keeping other edits made meanwhile."""
    state = _effort_files[str(path)]
    level, runs = state["aliases"].pop(model)
    if runs > 1:
        state["aliases"][model] = (level, runs - 1)
        return
    if not state["aliases"]:
        del _effort_files[str(path)]
    try:
        data = _read_settings(path)
        original = json.loads(state["original"] or "{}")
        configs = data.get("modelConfigs", {})
        aliases = configs.get("customAliases", {})
        before = original.get("modelConfigs", {}).get("customAliases", {})
        for name in names:
            if name in before:
                aliases[name] = before[name]
            else:
                aliases.pop(name, None)
        if not aliases and "customAliases" not in original.get("modelConfigs", {}):
            configs.pop("customAliases", None)
        if not configs and "modelConfigs" not in original:
            data.pop("modelConfigs", None)
        if state["original"] is not None and data == original:
            path.write_text(state["original"], encoding="utf-8")  # keep its layout
        elif state["original"] is None and not data:
            path.unlink(missing_ok=True)
            with contextlib.suppress(OSError):
                path.parent.rmdir()  # only if empty
        else:
            _write_settings(path, data)
    except (OSError, ValueError):
        pass  # gone or edited into something else: leave it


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
    effort: Optional[str] = None,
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
        model=with_effort(resolved_model, effort),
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
        with _effort_settings(cwd, resolved_model, effort), \
                powerchannel_link.mcp_injection("gemini_cli", cwd) as inj:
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