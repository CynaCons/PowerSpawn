"""
Codex CLI Provider
"""

import json
import subprocess
import threading
import time
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Iterator

from ..logger import log_spawn_start, log_spawn_complete, with_effort
from ..config import DEFAULT_SPAWN_TIMEOUT, settings
from ..proc import NEW_GROUP, kill_process_tree, track, untrack
from .types import AgentResult
from .. import channel as powerchannel_link

IS_WINDOWS = sys.platform == "win32"

from ..paths import get_workspace_dir

@dataclass
class CodexEvent:
    type: str
    data: dict = field(default_factory=dict)
    
    @property
    def is_message(self) -> bool:
        return self.type == "item.completed" and self.data.get("item", {}).get("type") == "agent_message"
    
    @property
    def is_command(self) -> bool:
        return self.data.get("item", {}).get("type") == "command_execution"
        
    @property
    def text(self) -> Optional[str]:
        if self.is_message:
            return self.data.get("item", {}).get("text")
        return None
        
    @property
    def command_output(self) -> Optional[str]:
        if self.is_command:
            return self.data.get("item", {}).get("aggregated_output")
        return None

def _parse_codex_event(line: str) -> Optional[CodexEvent]:
    try:
        data = json.loads(line)
        return CodexEvent(type=data.get("type", "unknown"), data=data)
    except json.JSONDecodeError:
        return None

def _has_channel() -> bool:
    worker = powerchannel_link.current_worker()
    return bool(worker and worker.channel)


def _spawn_codex_stream(
    prompt: str,
    model: str,
    bypass_sandbox: bool,
    working_dir: Optional[str],
    timeout: int,
    resume_session: Optional[str] = None,
    effort: Optional[str] = None,
) -> Iterator[CodexEvent]:
    cmd = ["codex", "exec", "--json"]
    # PowerChannel MCP for this run only, when the spawn has a channel.
    cmd.extend(powerchannel_link.codex_args() if _has_channel() else [])
    if model:
        cmd.extend(["--model", model])
    if effort:
        # A TOML literal string, like codex_args(): no double quotes reach cmd.exe.
        cmd.extend(["-c", f"model_reasoning_effort='{effort}'"])
        
    if bypass_sandbox:
        cmd.append("--dangerously-bypass-approvals-and-sandbox")
    else:
        cmd.extend(["--sandbox", "read-only"])
        
    cwd = working_dir or str(get_workspace_dir())
    cmd.extend(["-C", cwd])

    # Resume: `codex exec [options] resume <id> -` continues that thread (the
    # options go before `resume`). Use "-" to read the prompt from stdin.
    if resume_session:
        cmd.extend(["resume", resume_session])
    cmd.append("-")
    
    proc = None
    timer = None
    timed_out = {"v": False}
    try:
        proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            cwd=cwd,
            shell=IS_WINDOWS,
            encoding='utf-8',
            errors='replace',
            **NEW_GROUP,
        )
        track(proc.pid)

        # Watchdog: the streaming read below (`for line in proc.stdout`) has no
        # timeout of its own, so a codex worker that stalls mid-stream would hang
        # forever. Fire a process-TREE kill after `timeout`s; killing the process
        # closes stdout, which ends the loop instead of blocking indefinitely.
        # (shell=True means proc.pid is the cmd.exe wrapper — taskkill /T walks
        # the whole tree so the real codex child dies too.)
        def _on_timeout():
            timed_out["v"] = True
            if proc:
                kill_process_tree(proc.pid)
        if timeout:  # 0 = no limit
            timer = threading.Timer(timeout, _on_timeout)
            timer.start()

        if proc.stdin:
            proc.stdin.write(prompt)
            proc.stdin.close()

        if proc.stdout:
            for line in proc.stdout:
                line = line.strip()
                if line:
                    event = _parse_codex_event(line)
                    if event:
                        yield event

        proc.wait()

        if timed_out["v"]:
            yield CodexEvent(type="error", data={"message": f"Timed out after {timeout}s; process tree killed"})

    except Exception as e:
        yield CodexEvent(type="error", data={"message": str(e)})
    finally:
        if timer:
            timer.cancel()
        if proc and proc.poll() is None:
            kill_process_tree(proc.pid)
        if proc:
            untrack(proc.pid)

def spawn_codex(
    prompt: str,
    *,
    model: str = None,
    bypass_sandbox: bool = True,
    timeout: int = DEFAULT_SPAWN_TIMEOUT,
    task_summary: Optional[str] = None,
    working_dir: Optional[str] = None,
    session_id: Optional[str] = None,
    resume: bool = False,
    effort: Optional[str] = None,
) -> AgentResult:
    """
    Spawn a Codex CLI agent.

    Codex picks the thread id (reported in the thread.started event, returned as
    session_id). resume=True with session_id continues that thread.
    
    Context Handling:
        Codex CLI automatically loads AGENTS.md from the project root.
    """
    start_time = time.time()
    # No model requested: pass no --model so Codex uses the account's own default
    # (a hardcoded default breaks whenever OpenAI changes what an account may use).
    resolved_model = settings.get_model_alias("codex", model) if model else None

    sandbox_mode = "bypass" if bypass_sandbox else "read-only"
    spawn_id = log_spawn_start(
        agent="Codex",
        model=with_effort(resolved_model or "codex default", effort),
        prompt=prompt,
        tools=[f"sandbox:{sandbox_mode}"],
        task_summary=task_summary,
        agent_type="CLI"
    )
    
    events = list(_spawn_codex_stream(prompt, resolved_model, bypass_sandbox, working_dir, timeout,
                                      resume_session=session_id if resume else None,
                                      **({"effort": effort} if effort else {})))
    
    duration = time.time() - start_time
    
    final_text = ""
    command_outputs = []
    usage = {}
    error = None
    had_turn_completed = False
    
    for event in events:
        if event.type == "thread.started":
            session_id = event.data.get("thread_id")
        elif event.is_message:
            final_text = event.text or ""
        elif event.is_command:
            output = event.command_output
            if output:
                command_outputs.append(output)
        elif event.type == "turn.completed":
            usage = event.data.get("usage", {})
            had_turn_completed = True
        elif event.type == "error":
            error = event.data.get("message")
            
    # Success logic: no error AND (has message OR executed commands)
    success = error is None and (final_text != "" or (had_turn_completed and len(command_outputs) > 0))
    
    if not final_text and command_outputs:
        final_text = command_outputs[-1][:5000]
        
    log_spawn_complete(
        spawn_id=spawn_id,
        success=success,
        result_text=final_text,
        duration_seconds=duration,
        error=error
    )
    
    return AgentResult(
        success=success,
        text=final_text,
        spawn_id=spawn_id,
        session_id=session_id,
        usage=usage,
        error=error,
        model=resolved_model or "codex default",
        provider="codex"
    )
