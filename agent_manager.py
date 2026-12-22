"""
Agent Manager

Singleton class to manage agent state and synchronization.
Replaces global state and locks with a cleaner encapsulated approach.
"""

import threading
import uuid
from datetime import datetime, timezone
from typing import Dict, Optional, List, Set, Any
from collections import OrderedDict

class AgentManager:
    def __init__(self, max_completed: int = 100):
        self._lock = threading.Lock()
        self._running: Dict[str, Dict[str, Any]] = {}
        self._completed: OrderedDict[str, Dict[str, Any]] = OrderedDict()
        self._threads: Dict[str, threading.Thread] = {}
        self._events: Dict[str, threading.Event] = {}  # Events for sync
        self._terminated: set = set()  # ended by terminate(); the thread's late result is dropped
        self._max_completed = max_completed

    def register_start(self, agent_type: str, model: str, task: str,
                       name: Optional[str] = None, channel: Optional[str] = None,
                       agent_id: Optional[str] = None, effort: Optional[str] = None) -> str:
        """Register a new agent start. Returns agent_id.

        `name` is the worker's unique agent name, `channel` its PowerChannel channel (or None).
        `agent_id` reuses an existing id (a resumed agent keeps its id); it must not be running.
        `effort` is the reasoning effort asked for (None: the provider's default).
        """
        agent_id = agent_id or uuid.uuid4().hex[:8]
        now_iso = datetime.now(timezone.utc).isoformat().split('.')[0]

        with self._lock:
            if agent_id in self._running:
                raise ValueError(f"agent {agent_id} is still running")
            self._completed.pop(agent_id, None)  # its previous turn's result
            self._terminated.discard(agent_id)
            self._running[agent_id] = {
                "agent_id": agent_id,
                "agent_type": agent_type,
                "model": model,
                "started_at": now_iso,
                "task": task[:100].replace('\n', ' '),
                "name": name,
                "channel": channel,
            }
            if effort:
                self._running[agent_id]["effort"] = effort
            self._events[agent_id] = threading.Event()
            
        return agent_id
        
    def register_thread(self, agent_id: str, thread: threading.Thread):
        """Associate a background thread with an agent."""
        with self._lock:
            self._threads[agent_id] = thread
            
    def register_complete(self, agent_id: str, result_data: Dict[str, Any]):
        """Move agent from running to completed."""
        with self._lock:
            if agent_id in self._terminated and agent_id not in self._running:
                # terminate() already recorded this turn; keep its result, drop the thread's
                self._threads.pop(agent_id, None)
                return
            if agent_id in self._running:
                # Merge basic info with result data
                info = self._running.pop(agent_id)
                # Keep critical start info if not in result
                if "started_at" not in result_data:
                    result_data["started_at"] = info["started_at"]
                if "task" not in result_data:
                    result_data["task"] = info["task"]
                for key in ("agent_type", "model", "name", "channel"):
                    result_data.setdefault(key, info.get(key))
                if info.get("effort"):
                    result_data.setdefault("effort", info["effort"])
            
            # Ensure ID matches
            result_data["agent_id"] = agent_id
            result_data["completed_at"] = datetime.now(timezone.utc).isoformat().split('.')[0]
            
            self._completed[agent_id] = result_data
            
            # Prune old history
            while len(self._completed) > self._max_completed:
                self._completed.popitem(last=False)
                
            # Clean up thread ref
            self._threads.pop(agent_id, None)
            
            # Signal completion
            if agent_id in self._events:
                self._events[agent_id].set()
                # Don't delete event yet, waiter might need it
                
    def terminate(self, agent_id: str, reason: str = "terminated") -> Optional[Dict[str, Any]]:
        """End a running agent: kill the processes its thread started and record it as terminated.

        Returns the recorded result, or None when the agent is not running. An API agent has
        no process to kill; its HTTP call finishes in the background and its result is dropped.
        """
        from .proc import kill_thread_processes
        with self._lock:
            if agent_id not in self._running:
                return None
            thread = self._threads.get(agent_id)
            self._terminated.add(agent_id)
        # Record first, then kill: the killed thread's own result arrives later and is dropped.
        self.register_complete(agent_id, {
            "success": False,
            "result": "",
            "status": "terminated",
            "error": reason,
            "killed_processes": 0,
        })
        killed = kill_thread_processes(thread.ident if thread is not None else None)
        with self._lock:
            res = self._completed.get(agent_id)
            if res is not None:
                res["killed_processes"] = killed
        return self.get_result(agent_id)

    def get_running_list(self) -> List[Dict[str, Any]]:
        """Get snapshot of running agents."""
        now = datetime.now(timezone.utc)
        results = []
        with self._lock:
            for aid, info in self._running.items():
                elapsed = 0
                try:
                    start = datetime.fromisoformat(info["started_at"].replace("Z", "+00:00"))
                    elapsed = int((now - start).total_seconds())
                except Exception:
                    pass
                entry = {"id": aid, "sec": elapsed, "type": info.get("agent_type"),
                         "name": info.get("name")}
                if info.get("channel"):
                    entry["channel"] = info["channel"]
                if info.get("effort"):
                    entry["effort"] = info["effort"]
                results.append(entry)
        return results
        
    def get_recent_completed_ids(self, limit: int = 3) -> List[str]:
        with self._lock:
            keys = list(self._completed.keys())
            return keys[-limit:]
            
    def get_result(self, agent_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            return self._completed.get(agent_id)
            
    def names_in_use(self) -> frozenset:
        """Names of the workers still running in this PowerSpawn process."""
        with self._lock:
            return frozenset(i["name"] for i in self._running.values() if i.get("name"))

    def get_recent_completed(self, limit: int = 3) -> List[Dict[str, Any]]:
        """id, name and channel of the most recently completed agents."""
        with self._lock:
            items = list(self._completed.values())[-limit:]
        out = []
        for r in items:
            entry = {"id": r.get("agent_id"), "name": r.get("name"), "success": r.get("success")}
            if r.get("channel"):
                entry["channel"] = r["channel"]
            if r.get("effort"):
                entry["effort"] = r["effort"]
            out.append(entry)
        return out

    def is_running(self, agent_id: str) -> bool:
        with self._lock:
            return agent_id in self._running

    def get_running_info(self, agent_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            return self._running.get(agent_id)

    def wait_for_all(self, timeout: float = 300) -> Dict[str, Any]:
        """
        Efficiently wait for all currently running agents.
        Returns result dict suitable for tool output.
        """
        # Snapshot current running IDs and their events
        with self._lock:
            waiting_ids = list(self._running.keys())
            events = [self._events[aid] for aid in waiting_ids if aid in self._events]
            
        if not waiting_ids:
            # Nothing running, return recent
            with self._lock:
                recent = list(self._completed.values())[-5:]
            return {
                "status": "no_agents_running",
                "recent_results": recent
            }
            
        # Wait for all events
        # Note: threading.Event.wait is blocking, but we need to wait for MULTIPLE.
        # Simple approach: wait for each sequentially with deadline
        start_time = datetime.now()
        remaining = timeout
        
        for evt in events:
            if remaining <= 0:
                break
            if evt.wait(timeout=remaining):
                # Recalculate remaining time
                elapsed = (datetime.now() - start_time).total_seconds()
                remaining = timeout - elapsed
            else:
                # Timeout happened on this event
                remaining = 0
                
        # Collection time
        with self._lock:
            results = []
            still_running = []
            
            for aid in waiting_ids:
                if aid in self._completed:
                    results.append(self._completed[aid])
                else:
                    still_running.append(aid)
                    
        if still_running:
            return {
                "status": "timeout",
                "still_running": still_running,
                "completed_results": results
            }
        else:
            return {
                "status": "all_completed",
                "results": results
            }

# Singleton
agent_manager = AgentManager()
