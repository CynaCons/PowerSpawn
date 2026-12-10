"""Agent Board reporting for every spawn: board / board_port at spawn time,
start and finish bookends, and the port-to-server mapping."""

import asyncio
import json
import time

import pytest

from PowerSpawn import mcp_server
from PowerSpawn.providers.types import AgentResult

# The modules handle_spawn really uses (the PowerSpawn.* alias can load a second copy).
powerboard = mcp_server.powerboard
agent_manager = mcp_server.agent_manager

BOARD_ENV = ("POWERSPAWN_BOARD", "POWERSPAWN_BOARD_PORT", "POWERBOARD_BOARD", "POWERSCROLL_BOARD",
             "POWERBOARD_MCP_COMMAND", "POWERSCROLL_MCP_COMMAND", "POWERSPAWN_TIMEOUT")


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for key in BOARD_ENV:
        monkeypatch.delenv(key, raising=False)


def test_board_port_accepts_numbers_strings_and_host_port(monkeypatch):
    assert powerboard.board_port(None) is None
    assert powerboard.board_port(41777) == 41777
    assert powerboard.board_port("41778") == 41778
    assert powerboard.board_port("127.0.0.1:41790") == 41790
    monkeypatch.setenv("POWERSPAWN_BOARD_PORT", "41777")
    assert powerboard.board_port(None) == 41777
    assert powerboard.board_port(41778) == 41778  # the spawn's own port wins
    with pytest.raises(ValueError):
        powerboard.board_port("board")
    with pytest.raises(ValueError):
        powerboard.board_port(70000)


def test_reporting_is_opt_in_for_spawns_other_than_opencode(monkeypatch):
    assert not powerboard.wants_report()
    assert powerboard.wants_report(board="Dashboard")
    assert powerboard.wants_report(port=41777)
    monkeypatch.setenv("POWERSPAWN_BOARD_PORT", "41777")
    assert powerboard.wants_report()
    monkeypatch.delenv("POWERSPAWN_BOARD_PORT")
    monkeypatch.setenv("POWERSPAWN_BOARD", "all")
    assert powerboard.wants_report()
    monkeypatch.setenv("POWERSPAWN_BOARD", "off")
    assert not powerboard.wants_report(board="Dashboard", port=41777)


def test_port_picks_the_server_and_reaches_its_env(monkeypatch):
    assert powerboard.server_command(41777) == ["npx", "-y", powerboard.POWERSCROLL_PACKAGE]
    assert powerboard.server_command(41778) == ["npx", "-y", powerboard.POWERBOARD_PACKAGE]
    assert powerboard.server_command() == ["npx", "-y", powerboard.POWERBOARD_PACKAGE]
    monkeypatch.setenv("POWERBOARD_MCP_COMMAND", "node C:/x/server.js")
    assert powerboard.server_command(41777) == ["node", "C:/x/server.js"]
    env = powerboard.agent_env("codex-1", 41790)
    assert env["POWERBOARD_BRIDGE_PORT"] == env["POWERNOTE_BRIDGE_PORT"] == "41790"
    assert "POWERBOARD_BRIDGE_PORT" not in powerboard.port_env(None)


def test_start_and_finish_calls_go_to_the_given_port(monkeypatch):
    seen = []

    def fake_call(me, calls, port=None):
        seen.append(port)
        if calls[0] == ("board_list", {}):
            return [{"boards": [{"id": "b1", "title": "Agents"}]}]
        return [{"card": {"number": 9}} for _ in calls]

    monkeypatch.setattr(powerboard, "_call", fake_call)
    card, warn = powerboard.start_card("codex-1", "t", "d", [], port=41777)
    assert warn is None and card.number == 9 and card.port == 41777
    assert powerboard.finish_card(card, True, "ok", 3) is None
    assert seen == [41777, 41777, 41777]


def test_spawn_report_runs_beside_the_agent(monkeypatch):
    def slow_start(me, title, desc, labels, board=None, port=None):
        time.sleep(0.2)
        return powerboard.BoardCard(me, "b1", "Agents", 4, port), None

    closed = []
    monkeypatch.setattr(powerboard, "start_card", slow_start)
    monkeypatch.setattr(powerboard, "finish_card", lambda c, ok, s, d: closed.append((c.number, ok, s)))
    t0 = time.monotonic()
    report = powerboard.SpawnReport("codex-1", "t", "d", [], port=41777)
    assert time.monotonic() - t0 < 0.1  # the agent is not held up
    assert report.finish(True, "done") is None
    assert closed == [(4, True, "done")]
    assert report.info() == {"board_card": "#4", "board": "Agents"}


def _spawn(monkeypatch, args, spawn_func, agent_type="codex"):
    """Run handle_spawn and wait for the background worker."""
    out = json.loads(asyncio.run(mcp_server.handle_spawn(args, agent_type, spawn_func))[0].text)
    if "agent_id" in out:
        deadline = time.monotonic() + 5
        while agent_manager.get_result(out["agent_id"]) is None and time.monotonic() < deadline:
            time.sleep(0.02)
    return out


def _board_fakes(monkeypatch):
    log = {"start": [], "finish": []}

    def start(me, title, desc, labels, board=None, port=None):
        log["start"].append({"me": me, "title": title, "labels": labels, "board": board, "port": port})
        return powerboard.BoardCard(me, "b1", "Agents", 12, port), None

    monkeypatch.setattr(powerboard, "start_card", start)
    monkeypatch.setattr(powerboard, "finish_card",
                        lambda c, ok, s, d: log["finish"].append({"ok": ok, "summary": s, "port": c.port}))
    return log


def test_any_spawn_reports_start_and_finish_on_the_given_board(monkeypatch):
    log = _board_fakes(monkeypatch)
    got = {}

    def fake_codex(prompt, model=None, timeout=None):
        got["kwargs"] = {"prompt": prompt, "model": model}
        return AgentResult(success=True, text="All green.")

    out = _spawn(monkeypatch, {"prompt": "Fix the login bug\nDetails...", "model": "sol",
                               "name": "codex-login", "board": "Agents", "board_port": 41777}, fake_codex)
    assert out["status"] == "running" and out["board"]["board_port"] == 41777
    assert "board" not in got["kwargs"]  # board args never reach the provider
    assert log["start"] == [{"me": "codex-login", "title": "Fix the login bug", "labels": ["codex", "sol"],
                             "board": "Agents", "port": 41777}]
    assert log["finish"] == [{"ok": True, "summary": "All green.", "port": 41777}]
    result = agent_manager.get_result(out["agent_id"])
    assert result["board_card"] == "#12" and result["board"] == "Agents"


def test_a_failed_or_crashed_spawn_closes_its_card_as_failed(monkeypatch):
    log = _board_fakes(monkeypatch)

    def failing(prompt, timeout=None):
        return AgentResult(success=False, text="", error="exit 1: tests failed")

    def crashing(prompt, timeout=None):
        raise RuntimeError("cli not found")

    _spawn(monkeypatch, {"prompt": "t", "board_port": 41778}, failing, "claude")
    _spawn(monkeypatch, {"prompt": "t", "board_port": 41778}, crashing, "copilot")
    assert [(f["ok"], f["summary"]) for f in log["finish"]] == [
        (False, "exit 1: tests failed"), (False, "cli not found")]


def test_no_board_means_no_report(monkeypatch):
    log = _board_fakes(monkeypatch)
    out = _spawn(monkeypatch, {"prompt": "t"}, lambda prompt, timeout=None: AgentResult(True, "x"), "cursor")
    assert "board" not in out and log["start"] == [] and log["finish"] == []
    assert "board_card" not in agent_manager.get_result(out["agent_id"])


def test_board_trouble_is_a_warning_not_a_failure(monkeypatch):
    monkeypatch.setattr(powerboard, "start_card", lambda *a, **kw: (None, "PowerBoard board unavailable: x"))
    out = _spawn(monkeypatch, {"prompt": "t", "board_port": 41777},
                 lambda prompt, timeout=None: AgentResult(True, "x"), "codex")
    result = agent_manager.get_result(out["agent_id"])
    assert result["success"] is True
    assert result["board_warning"] == "PowerBoard board unavailable: x"


def test_bad_port_is_refused_before_anything_starts(monkeypatch):
    log = _board_fakes(monkeypatch)
    out = _spawn(monkeypatch, {"prompt": "t", "board_port": "notaport"},
                 lambda prompt, timeout=None: AgentResult(True, "x"), "codex")
    assert out["success"] is False and out["error_type"] == "BoardError"
    assert log["start"] == []


def test_opencode_gets_the_port_and_keeps_its_own_card(monkeypatch):
    log = _board_fakes(monkeypatch)
    got = {}

    def fake_opencode(prompt, timeout=None, agent_name=None, board=None, board_port=None):
        got.update(board=board, board_port=board_port)
        return AgentResult(True, "x")

    _spawn(monkeypatch, {"prompt": "t", "board": "Agents", "board_port": 41777}, fake_opencode, "opencode")
    assert got == {"board": "Agents", "board_port": 41777}
    assert log["start"] == []  # no second card from the generic report


def test_every_spawn_tool_takes_board_and_board_port():
    tools = {t.name: t.inputSchema["properties"] for t in asyncio.run(mcp_server.list_tools())}
    spawns = [n for n in tools if n.startswith("spawn_")]
    assert len(spawns) == 10
    for name in spawns:
        assert "board" in tools[name] and tools[name]["board_port"]["type"] == "integer", name
