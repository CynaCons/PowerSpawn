"""terminate_agent: kill a running agent's process tree and record it as terminated."""
import asyncio
import importlib
import json
import sys
import threading
import time

import pytest

from PowerSpawn.agent_manager import AgentManager

# the proc module agent_manager itself uses (tests alias PowerSpawn/powerspawn)
proc = importlib.import_module(AgentManager.__module__.rsplit(".", 1)[0] + ".proc")


SLEEP = [sys.executable, "-c", "import time; time.sleep(60)"]


def _run_agent(mgr, aid, out):
    def body():
        rc, so, se, to = proc.run_captured(SLEEP, timeout=120, shell=False)
        out["rc"] = rc
        mgr.register_complete(aid, {"success": rc == 0, "result": "natural end"})
    t = threading.Thread(target=body, daemon=True)
    mgr.register_thread(aid, t)
    t.start()
    return t


def _wait_tracked(t, timeout=10):
    end = time.time() + timeout
    while time.time() < end:
        with proc._live_lock:
            if proc._live.get(t.ident):
                return True
        time.sleep(0.05)
    return False


def test_terminate_kills_the_process_and_records_it():
    mgr = AgentManager()
    aid = mgr.register_start("claude", "m", "long task", name="w1")
    out = {}
    t = _run_agent(mgr, aid, out)
    assert _wait_tracked(t)
    t0 = time.time()
    res = mgr.terminate(aid, "stop requested")
    assert res["status"] == "terminated" and res["error"] == "stop requested"
    assert res["killed_processes"] == 1 and res["name"] == "w1"
    t.join(20)
    assert not t.is_alive() and time.time() - t0 < 20
    # the thread's late result does not overwrite the terminated record
    assert mgr.get_result(aid)["status"] == "terminated"
    assert not mgr.is_running(aid)
    with proc._live_lock:
        assert t.ident not in proc._live


def test_terminate_not_running_returns_none():
    mgr = AgentManager()
    assert mgr.terminate("nope") is None
    aid = mgr.register_start("claude", "m", "t")
    mgr.register_complete(aid, {"success": True, "result": "ok"})
    assert mgr.terminate(aid) is None
    assert mgr.get_result(aid)["result"] == "ok"


def test_a_resumed_turn_after_terminate_records_normally():
    mgr = AgentManager()
    aid = mgr.register_start("claude", "m", "t")
    mgr.terminate(aid)
    mgr.register_start("claude", "m", "t2", agent_id=aid)
    mgr.register_complete(aid, {"success": True, "result": "second turn"})
    assert mgr.get_result(aid)["result"] == "second turn"


@pytest.mark.skipif(sys.platform == "win32", reason="process groups are POSIX")
def test_cli_processes_run_in_their_own_group():
    import os
    seen = {}

    def body():
        orig = proc.track

        def spy(pid):
            seen["pgid"] = os.getpgid(pid)
            orig(pid)
        proc.track = spy
        try:
            proc.run_captured([sys.executable, "-c", "pass"], timeout=30, shell=False)
        finally:
            proc.track = orig
    t = threading.Thread(target=body)
    t.start()
    t.join(30)
    assert seen["pgid"] != os.getpgid(0)


def test_terminate_tool_listed_and_handles_unknown():
    from PowerSpawn import mcp_server
    tools = asyncio.run(mcp_server.list_tools())
    assert "terminate_agent" in {t.name for t in tools}
    out = asyncio.run(mcp_server.call_tool("terminate_agent", {"agent_id": "zzzz"}))
    data = json.loads(out[0].text)
    assert data["success"] is False and data["error_type"] == "NotRunning"
    out = asyncio.run(mcp_server.call_tool("terminate_agent", {"agent_id": "all"}))
    assert json.loads(out[0].text)["count"] == 0
