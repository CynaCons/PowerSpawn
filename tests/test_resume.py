"""Resumable agents: spawn returns an agent_id; resume(agent_id, prompt) continues it."""
import asyncio
import json

import pytest

from PowerSpawn.providers.types import AgentResult


def _log_stubs(monkeypatch, module):
    monkeypatch.setattr(module, "log_spawn_start", lambda **kw: "sid")
    monkeypatch.setattr(module, "log_spawn_complete", lambda *a, **kw: None)


def _fake_run(monkeypatch, module, stdout="out", returncode=0):
    seen = {}

    def fake(cmd, cwd=None, timeout=None, stdin_text=None, **_):
        seen.update(cmd=cmd, cwd=cwd, stdin=stdin_text)
        return returncode, stdout, "", False

    monkeypatch.setattr(module, "run_captured", fake)
    return seen


def _flag(cmd, flag):
    return cmd[cmd.index(flag) + 1]


# --------------------------------------------------------------------------
# Providers: new runs pin or report a session id, resumed runs continue it
# --------------------------------------------------------------------------

def test_claude_new_and_resume(monkeypatch, tmp_path):
    from PowerSpawn.providers import claude
    _log_stubs(monkeypatch, claude)
    (tmp_path / "AGENTS.md").write_text("SHARED BRIEF")
    out = json.dumps({"type": "result", "subtype": "success", "result": "hi", "session_id": "u-1"})
    seen = _fake_run(monkeypatch, claude, out)
    res = claude.spawn_claude("task", session_id="u-1", working_dir=str(tmp_path))
    assert _flag(seen["cmd"], "--session-id") == "u-1" and "--resume" not in seen["cmd"]
    assert "SHARED BRIEF" in seen["stdin"] and res.session_id == "u-1"

    claude.spawn_claude("follow-up", session_id="u-1", resume=True, working_dir=str(tmp_path))
    assert _flag(seen["cmd"], "--resume") == "u-1" and "--session-id" not in seen["cmd"]
    assert "SHARED BRIEF" not in seen["stdin"]  # the conversation already has it


def test_copilot_new_and_resume(monkeypatch):
    from PowerSpawn.providers import copilot
    _log_stubs(monkeypatch, copilot)
    seen = _fake_run(monkeypatch, copilot)
    res = copilot.spawn_copilot("task", session_id="u-2")
    assert "--session-id=u-2" in seen["cmd"] and res.session_id == "u-2"
    copilot.spawn_copilot("again", session_id="u-2", resume=True)
    assert "--resume=u-2" in seen["cmd"]


def test_gemini_cli_new_and_resume(monkeypatch):
    from PowerSpawn.providers import gemini_cli
    _log_stubs(monkeypatch, gemini_cli)
    seen = _fake_run(monkeypatch, gemini_cli)
    res = gemini_cli.spawn_gemini_cli("task", session_id="u-3")
    assert _flag(seen["cmd"], "--session-id") == "u-3" and res.session_id == "u-3"
    gemini_cli.spawn_gemini_cli("again", session_id="u-3", resume=True)
    assert _flag(seen["cmd"], "--resume") == "u-3"


def test_grok_new_and_resume(monkeypatch):
    from PowerSpawn.providers import grok
    _log_stubs(monkeypatch, grok)
    out = json.dumps({"text": "ok", "stopReason": "end_turn", "sessionId": "u-4"})
    seen = _fake_run(monkeypatch, grok, out)
    res = grok.spawn_grok("task", session_id="u-4")
    assert _flag(seen["cmd"], "--session-id") == "u-4" and res.session_id == "u-4"
    grok.spawn_grok("again", session_id="u-4", resume=True)
    assert _flag(seen["cmd"], "--resume") == "u-4"


def test_cursor_reads_session_from_json_and_resumes(monkeypatch):
    from PowerSpawn.providers import cursor
    _log_stubs(monkeypatch, cursor)
    out = json.dumps({"type": "result", "subtype": "success", "is_error": False,
                      "result": "Done.", "session_id": "chat-9"})
    seen = _fake_run(monkeypatch, cursor, out)
    res = cursor.spawn_cursor("task")
    assert _flag(seen["cmd"], "--output-format") == "json" and "--resume" not in seen["cmd"]
    assert res.success and res.text == "Done." and res.session_id == "chat-9"
    cursor.spawn_cursor("again", session_id="chat-9", resume=True)
    assert _flag(seen["cmd"], "--resume") == "chat-9"


def test_cursor_error_result_and_plain_text_fallback(monkeypatch):
    from PowerSpawn.providers import cursor
    _log_stubs(monkeypatch, cursor)
    _fake_run(monkeypatch, cursor, json.dumps({"type": "result", "subtype": "error", "is_error": True,
                                               "result": "quota", "session_id": "c"}))
    res = cursor.spawn_cursor("task")
    assert not res.success and "quota" in (res.error or "")
    _fake_run(monkeypatch, cursor, "plain answer")  # an older CLI that ignores json
    res = cursor.spawn_cursor("task")
    assert res.success and res.text == "plain answer" and res.session_id is None


def test_opencode_session_from_events_and_resume(monkeypatch):
    from PowerSpawn.providers import opencode
    _log_stubs(monkeypatch, opencode)
    monkeypatch.setattr(opencode.powerboard, "start_card", lambda *a, **k: (None, None))
    events = "\n".join(json.dumps(e) for e in [
        {"type": "step_start", "sessionID": "ses_abc"},
        {"type": "text", "sessionID": "ses_abc", "part": {"text": "done"}},
    ])
    seen = _fake_run(monkeypatch, opencode, events)
    res = opencode.spawn_opencode("task")
    assert res.session_id == "ses_abc" and "--session" not in seen["cmd"]
    opencode.spawn_opencode("again", session_id="ses_abc", resume=True)
    assert _flag(seen["cmd"], "--session") == "ses_abc"


def test_codex_resume_command(monkeypatch):
    from PowerSpawn.providers import codex

    class FakeProc:
        pid = 1
        def __init__(self, cmd, **kw):
            FakeProc.cmd = cmd
            self.stdin = type("S", (), {"write": lambda s, x: None, "close": lambda s: None})()
            self.stdout = iter([json.dumps({"type": "thread.started", "thread_id": "th-1"}) + "\n",
                                json.dumps({"type": "item.completed",
                                            "item": {"type": "agent_message", "text": "ok"}}) + "\n"])
        def wait(self): return 0
        def poll(self): return 0

    monkeypatch.setattr(codex.subprocess, "Popen", FakeProc)
    _log_stubs(monkeypatch, codex)
    res = codex.spawn_codex("task")
    assert res.session_id == "th-1" and "resume" not in FakeProc.cmd and FakeProc.cmd[-1] == "-"
    codex.spawn_codex("again", session_id="th-1", resume=True)
    assert FakeProc.cmd[-3:] == ["resume", "th-1", "-"]
    assert FakeProc.cmd.index("--json") < FakeProc.cmd.index("resume")  # exec options first


# --------------------------------------------------------------------------
# The store
# --------------------------------------------------------------------------

def test_store_find_by_id_or_name_and_survives_restart(tmp_path):
    from PowerSpawn.sessions import SessionStore, is_resumable
    path = tmp_path / "s.json"
    store = SessionStore(path)
    store.record("a1", agent_type="claude", session_id="u", name="fixer", working_dir="/w")
    store.record("a2", agent_type="codex", name="other")  # no session reported
    again = SessionStore(path)  # PowerSpawn restarted
    assert again.find("a1")["session_id"] == "u" and again.find("fixer")["agent_id"] == "a1"
    assert is_resumable(again.find("a1")) and not is_resumable(again.find("a2"))
    assert again.find("nobody") is None
    rec = again.record("a1", agent_type="claude", name="fixer")
    assert rec["turns"] == 2 and rec["session_id"] == "u" and rec["working_dir"] == "/w"


def test_store_keeps_newest_records(tmp_path, monkeypatch):
    from PowerSpawn import sessions
    monkeypatch.setattr(sessions, "MAX_RECORDS", 3)
    store = sessions.SessionStore(tmp_path / "s.json")
    for i in range(5):
        store.record(f"a{i}", agent_type="claude", session_id=str(i))
    assert store.get("a0") is None and store.get("a4") is not None


def test_api_transcript_replay(tmp_path):
    from PowerSpawn.sessions import SessionStore, is_resumable, replay_prompt
    store = SessionStore(tmp_path / "s.json")
    rec = store.record("g", agent_type="gemini", prompt="What is 2+2?", reply="4")
    assert is_resumable(rec)
    text = replay_prompt(rec, "And times 3?")
    assert "What is 2+2?" in text and "4" in text and text.endswith("And times 3?")


# --------------------------------------------------------------------------
# The MCP tools: spawn -> result -> resume keeps the agent_id
# --------------------------------------------------------------------------

def _call(coro):
    return json.loads(asyncio.run(coro)[0].text)


def _wait():
    from PowerSpawn import mcp_server
    mcp_server.agent_manager.wait_for_all(10)


def test_spawn_then_resume_same_agent(monkeypatch, tmp_path):
    from PowerSpawn import mcp_server
    calls = []

    def fake_claude(prompt, *, model=None, timeout=0, working_dir=None,
                    dangerously_skip_permissions=True, session_id=None, resume=False):
        calls.append(dict(prompt=prompt, model=model, working_dir=working_dir,
                          skip=dangerously_skip_permissions, session_id=session_id, resume=resume))
        return AgentResult(success=True, text=f"reply {len(calls)}", session_id=session_id)

    monkeypatch.setitem(mcp_server.SPAWN_FUNCS, "claude", fake_claude)
    first = _call(mcp_server.handle_spawn(
        {"prompt": "fix it", "name": "fixer", "model": "opus", "working_dir": str(tmp_path),
         "dangerously_skip_permissions": False}, "claude", fake_claude))
    agent_id = first["agent_id"]
    assert "resume(" in first["resume"]
    _wait()
    done = _call(mcp_server.handle_result({"agent_id": agent_id}))
    assert done["resumable"] and done["session_id"] == calls[0]["session_id"] and not calls[0]["resume"]

    again = _call(mcp_server.handle_resume({"agent_id": "fixer", "prompt": "now add a test"}))
    assert again["agent_id"] == agent_id and again["name"] == "fixer"
    _wait()
    second = calls[1]
    assert second["resume"] and second["session_id"] == calls[0]["session_id"]
    assert second["working_dir"] == str(tmp_path) and second["model"] == "opus"
    assert second["skip"] is False and second["prompt"] == "now add a test"
    res = _call(mcp_server.handle_result({"agent_id": agent_id}))
    assert res["result"] == "reply 2" and res["turn"] == 2
    listed = _call(mcp_server.handle_list())
    assert any(a["agent_id"] == agent_id for a in listed["resumable"])


def test_resume_refusals(monkeypatch):
    import threading
    from PowerSpawn import mcp_server
    assert _call(mcp_server.handle_resume({"agent_id": "nope", "prompt": "x"}))["error_type"] == "NotFound"
    assert _call(mcp_server.handle_resume({"agent_id": "", "prompt": "x"}))["error_type"] == "InvalidArguments"

    gate = threading.Event()

    def slow(prompt, *, model=None, timeout=0, working_dir=None, session_id=None, resume=False):
        gate.wait(5)
        return AgentResult(success=True, text="ok", session_id=session_id or "s")

    monkeypatch.setitem(mcp_server.SPAWN_FUNCS, "copilot", slow)
    first = _call(mcp_server.handle_spawn({"prompt": "a"}, "copilot", slow))
    gate.set()
    _wait()
    mcp_server.session_store.record(first["agent_id"], agent_type="copilot")  # still resumable
    # Pretend it's running again: resume is refused.
    mcp_server.agent_manager.register_start("copilot", "m", "t", agent_id=first["agent_id"])
    refused = _call(mcp_server.handle_resume({"agent_id": first["agent_id"], "prompt": "x"}))
    assert refused["error_type"] == "AgentRunning"
    mcp_server.agent_manager.register_complete(first["agent_id"], {"success": True})


def test_api_agent_resume_replays_history(monkeypatch):
    from PowerSpawn import mcp_server
    prompts = []

    def fake_gemini(prompt, *, model=None, system_prompt=None):
        prompts.append(prompt)
        return AgentResult(success=True, text="Paris")

    monkeypatch.setitem(mcp_server.SPAWN_FUNCS, "gemini", fake_gemini)
    first = _call(mcp_server.handle_spawn({"prompt": "Capital of France?"}, "gemini", fake_gemini))
    _wait()
    _call(mcp_server.handle_resume({"agent_id": first["agent_id"], "prompt": "And its population?"}))
    _wait()
    assert "Capital of France?" in prompts[1] and "Paris" in prompts[1]
    assert prompts[1].endswith("And its population?")


def test_resume_tool_is_listed():
    from PowerSpawn import mcp_server
    tools = {t.name: t for t in asyncio.run(mcp_server.list_tools())}
    assert set(tools["resume"].inputSchema["required"]) == {"agent_id", "prompt"}
    assert set(mcp_server.SPAWN_FUNCS) == {n[len("spawn_"):] for n in tools if n.startswith("spawn_")}


def test_resume_reports_to_the_same_board(monkeypatch):
    from PowerSpawn import mcp_server
    seen = []

    def fake(prompt, *, model=None, timeout=0, working_dir=None, session_id=None, resume=False):
        return AgentResult(success=True, text="ok", session_id=session_id)

    class FakeReport:
        def __init__(self, *a, board=None, port=None, **k):
            seen.append((board, port))
        def finish(self, *a): return None
        def info(self): return {}

    monkeypatch.setattr(mcp_server.powerboard, "SpawnReport", FakeReport)
    monkeypatch.setitem(mcp_server.SPAWN_FUNCS, "copilot", fake)
    first = _call(mcp_server.handle_spawn({"prompt": "a", "board": "Agents", "board_port": 41777},
                                          "copilot", fake))
    _wait()
    _call(mcp_server.handle_resume({"agent_id": first["agent_id"], "prompt": "b"}))
    _wait()
    assert seen == [("Agents", 41777), ("Agents", 41777)]
