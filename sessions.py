"""
Resumable agents: the agent_id -> CLI session map.

Every spawn records the agent's provider, its CLI session id, working
directory, model, name and channel here, so `resume(agent_id, prompt)` can send
the same agent a new prompt later, even after PowerSpawn restarted. The
coordinator no longer has to keep a worker alive, polling a channel, just to
ask it a follow-up.

How each provider resumes (all native, except the API agents):

    claude      new: --session-id <uuid>   resume: --resume <uuid>
    copilot     new: --session-id <uuid>   resume: --resume=<uuid>
    gemini_cli  new: --session-id <uuid>   resume: --resume <uuid>
    grok        new: --session-id <uuid>   resume: --resume <uuid>
    codex       id from the thread.started event;  resume: codex exec resume <id> -
    opencode    id from the sessionID of its JSON events;  resume: --session <id>
    cursor      id from the session_id of its JSON result;  resume: --resume <id>
    grok_api, gemini, mistral (API agents, stateless): PowerSpawn keeps the
                conversation and replays it in front of the new prompt.

The store is a JSON file, <state dir>/sessions.json (next to IAC.md), so it
belongs to the workspace. It keeps the newest MAX_RECORDS agents.
"""

from __future__ import annotations

import json
import os
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from .paths import get_state_dir

# Providers whose CLI takes a session id we pick up front.
PRESET_ID = frozenset({"claude", "copilot", "gemini_cli", "grok"})
# Providers whose CLI picks the id; PowerSpawn reads it from the run's output.
REPORTED_ID = frozenset({"codex", "opencode", "cursor"})
NATIVE = PRESET_ID | REPORTED_ID
# Stateless API agents: resumed by replaying the conversation PowerSpawn kept.
TRANSCRIPT = frozenset({"grok_api", "gemini", "mistral"})

MAX_RECORDS = 500
MAX_TRANSCRIPT_TURNS = 20      # API agents: turns replayed on resume
MAX_TRANSCRIPT_CHARS = 60_000  # ... and at most this much text


def new_session_id() -> str:
    return str(uuid.uuid4())


def _now() -> str:
    return datetime.now(timezone.utc).isoformat().split(".")[0]


def store_path() -> Path:
    override = os.environ.get("POWERSPAWN_SESSIONS_FILE")
    return Path(override) if override else get_state_dir() / "sessions.json"


class SessionStore:
    """agent_id -> {agent_type, session_id, name, working_dir, model, channel, ...}."""

    def __init__(self, path: Optional[Path] = None):
        self._path = path
        self._lock = threading.Lock()

    @property
    def path(self) -> Path:
        return self._path or store_path()

    def _load(self) -> dict:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}

    def _save(self, data: dict) -> None:
        if len(data) > MAX_RECORDS:
            newest = sorted(data.items(), key=lambda kv: kv[1].get("updated_at", ""))[-MAX_RECORDS:]
            data = dict(newest)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, self.path)

    def get(self, agent_id: str) -> Optional[dict]:
        with self._lock:
            rec = self._load().get(agent_id)
        return dict(rec, agent_id=agent_id) if rec else None

    def find(self, key: str) -> Optional[dict]:
        """A record by agent_id, else the newest one with that agent name."""
        key = (key or "").strip()
        if not key:
            return None
        with self._lock:
            data = self._load()
        if key in data:
            return dict(data[key], agent_id=key)
        named = [(aid, r) for aid, r in data.items() if r.get("name") == key.lower()]
        if not named:
            return None
        aid, rec = max(named, key=lambda kv: kv[1].get("updated_at", ""))
        return dict(rec, agent_id=aid)

    def record(self, agent_id: str, *, agent_type: str, session_id: Optional[str] = None,
               name: Optional[str] = None, working_dir: Optional[str] = None,
               model: Optional[str] = None, channel: Optional[str] = None,
               prompt: Optional[str] = None, reply: Optional[str] = None,
               options: Optional[dict] = None) -> dict:
        """Create or update an agent's record after a run (first spawn or resume)."""
        with self._lock:
            data = self._load()
            rec = data.get(agent_id) or {"agent_type": agent_type, "created_at": _now(), "turns": 0}
            rec["agent_type"] = agent_type
            if session_id:
                rec["session_id"] = session_id
            for key, value in (("name", name), ("working_dir", working_dir), ("model", model)):
                if value:
                    rec[key] = value
            rec["channel"] = channel  # the last turn's channel; resume reuses it
            if options:
                rec["options"] = {**rec.get("options", {}), **options}
            rec["turns"] = int(rec.get("turns", 0)) + 1
            rec["updated_at"] = _now()
            if agent_type in TRANSCRIPT and prompt is not None:
                turns = rec.get("transcript", []) + [{"user": prompt, "assistant": reply or ""}]
                rec["transcript"] = turns[-MAX_TRANSCRIPT_TURNS:]
            data[agent_id] = rec
            self._save(data)
            return dict(rec, agent_id=agent_id)

    def list(self, limit: int = 20) -> list[dict]:
        with self._lock:
            data = self._load()
        items = sorted(data.items(), key=lambda kv: kv[1].get("updated_at", ""), reverse=True)[:limit]
        out = []
        for aid, r in items:
            entry = {"agent_id": aid, "name": r.get("name"), "agent_type": r.get("agent_type"),
                     "turns": r.get("turns", 0), "updated_at": r.get("updated_at"),
                     "resumable": is_resumable(r)}
            effort = (r.get("options") or {}).get("effort")
            if effort:
                entry["effort"] = effort
            out.append(entry)
        return out


def is_resumable(rec: Optional[dict]) -> bool:
    if not rec:
        return False
    kind = rec.get("agent_type")
    if kind in TRANSCRIPT:
        return bool(rec.get("transcript"))
    return kind in NATIVE and bool(rec.get("session_id"))


def replay_prompt(rec: dict, prompt: str) -> str:
    """For an API agent: the earlier turns, newest kept, in front of the new prompt."""
    turns = list(rec.get("transcript", []))
    blocks: list[str] = []
    size = 0
    for turn in reversed(turns):
        block = f"[user]\n{turn.get('user', '')}\n\n[you]\n{turn.get('assistant', '')}"
        if size + len(block) > MAX_TRANSCRIPT_CHARS and blocks:
            break
        blocks.insert(0, block)
        size += len(block)
    history = "\n\n".join(blocks)
    return ("This continues an earlier conversation with you. The earlier turns, oldest first:\n\n"
            f"{history}\n\n[end of earlier turns]\n\nThe new message:\n\n{prompt}")


session_store = SessionStore()
