"""Batch management calls: result and terminate_agent for several agents in one call."""
import asyncio
import json

from PowerSpawn import mcp_server


def _call(name, args):
    out = asyncio.run(mcp_server.call_tool(name, args))
    return json.loads(out[0].text)


def test_result_for_many_agents_in_one_call(monkeypatch):
    mgr = mcp_server.agent_manager
    done_id = mgr.register_start("claude", "m", "finished task", name="b-done")
    mgr.register_complete(done_id, {"success": True, "result": "ok"})
    run_id = mgr.register_start("codex", "m", "running task", name="b-run")
    try:
        data = _call("result", {"agent_ids": [done_id, run_id, "nope", done_id]})
        by_id = {r.get("agent_id"): r for r in data["results"]}
        assert len(data["results"]) == 3
        assert by_id[run_id]["status"] == "running" and by_id[run_id]["name"] == "b-run"
        assert by_id["nope"]["status"] == "not_found"
        assert by_id[done_id].get("result") == "ok"
        assert data["counts"]["running"] == 1 and data["counts"]["not_found"] == 1
    finally:
        mgr.register_complete(run_id, {"success": True, "result": "cleanup"})


def test_result_single_shape_and_bad_lists():
    assert _call("result", {"agent_id": "zzzz"}) == {"status": "not_found", "message": "No agent found with this ID."}
    assert _call("result", {"agent_ids": []})["error_type"] == "InvalidArguments"
    assert _call("result", {"agent_ids": ["x"] * 51})["error_type"] == "InvalidArguments"
    assert _call("result", {})["error_type"] == "InvalidArguments"


def test_terminate_several_by_id_or_name():
    mgr = mcp_server.agent_manager
    a = mgr.register_start("claude", "m", "t1", name="b-one")
    b = mgr.register_start("claude", "m", "t2", name="b-two")
    data = _call("terminate_agent", {"agent_ids": [a, "b-two", "ghost"], "reason": "batch stop"})
    assert data["count"] == 2
    assert {t["agent_id"] for t in data["terminated"]} == {a, b}
    assert data["not_running"] == ["ghost"]
    assert mgr.get_result(a)["status"] == "terminated"
    assert mgr.get_result(b)["error"] == "batch stop"


def test_schemas_offer_agent_ids():
    tools = {t.name: t for t in asyncio.run(mcp_server.list_tools())}
    assert "agent_ids" in tools["result"].inputSchema["properties"]
    assert "agent_ids" in tools["terminate_agent"].inputSchema["properties"]
