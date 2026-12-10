"""PowerPlan <-> Agent Board <-> spawns: kickoff_plan, sync_plan, spawn plan args."""

import asyncio
import json
import time

import pytest

pytest.importorskip("powerplan.editing")  # powerplan >= 0.12

from PowerSpawn import mcp_server
from PowerSpawn.providers.types import AgentResult

powerboard = mcp_server.powerboard
plan_link = mcp_server.plan_link
agent_manager = mcp_server.agent_manager

PLAN = """# Editor plan

**Goal:** Edit plans in place.
**Agent:** claude-opus-5-5

## v0.12 — Safe writes

### v0.12.1 — [SAFE-01] Cross-process lock (ACTIVE)
**Goal:** No lost writes.
- [x] base_version on mutate_and_save [agent: claude]
- [ ] OS file lock [agent: codex-5.3]
  - [x] fcntl
  - [ ] msvcrt
- [ ] A 409 carries the current file
- [ ] Owner request: say which agent changed the row
"""


class FakeBoard:
    """Just enough of the board tools for kick-off and sync."""

    def __init__(self):
        self.cards = {}
        self.n = 0
        self.log = []

    def __call__(self, me, calls, port=None):
        out = []
        for item in calls:
            if callable(item):
                item = item(out)
            name, args = item
            self.log.append((name, args, port))
            if name == "board_list":
                out.append({"boards": [{"id": "b1", "title": "Safe writes"}]})
            elif name == "board_read":
                out.append({"cards": [{k: v for k, v in c.items() if k != "description"} for c in self.cards.values()]})
            elif name == "card_get":
                out.append({"card": self.cards[int(args["card"])]})
            elif name == "card_create":
                self.n += 1
                c = {"number": self.n, "title": args["title"], "description": args.get("description", ""),
                     "column": args.get("column", "todo"), "labels": args.get("labels", []),
                     "assignee": args.get("assignee") or None, "checklist": args.get("checklist", [])}
                self.cards[self.n] = c
                out.append({"card": c})
            elif name == "card_move":
                self.cards[int(args["card"])]["column"] = args["to"]
                out.append({"ok": True})
            else:
                out.append({"ok": True})
        return out


@pytest.fixture()
def board(monkeypatch):
    fb = FakeBoard()
    monkeypatch.setattr(powerboard, "_call", fb)
    for k in ("POWERSPAWN_BOARD", "POWERSPAWN_BOARD_PORT", "POWERBOARD_BOARD"):
        monkeypatch.delenv(k, raising=False)
    return fb


@pytest.fixture()
def plan(tmp_path):
    p = tmp_path / "pln_editor.md"
    p.write_text(PLAN, encoding="utf-8")
    return p


def test_read_iteration_defaults_to_the_current_one(plan):
    it = plan_link.read_iteration(str(plan))
    assert (it.version, it.wp, it.title, it.plan_agent) == ("v0.12.1", "SAFE-01", "Cross-process lock", "claude-opus-5-5")
    assert [t.text for t in it.tasks][:2] == ["base_version on mutate_and_save", "OS file lock"]
    assert it.tasks[1].agent == "codex-5.3" and it.tasks[1].subtasks == [
        {"text": "fcntl", "done": True}, {"text": "msvcrt", "done": False}]
    assert plan_link.find_task(it, "#3").text == "A 409 carries the current file"
    assert plan_link.find_task(it, "file lock").index == 2
    with pytest.raises(plan_link.PlanLinkError):
        plan_link.find_task(it, 9)


def test_kickoff_makes_one_card_per_task(board, plan):
    out = plan_link.kickoff(str(plan), port=41777)
    cols = {c["task"]: c["column"] for c in out["cards"]}
    assert cols == {1: "done", 2: "todo", 3: "todo", 4: "waiting"}
    c2 = board.cards[2]
    assert c2["labels"] == ["v0.12.1", "SAFE-01", "plan"]
    assert c2["assignee"] == "codex-5.3"
    assert c2["checklist"] == [{"text": "fcntl", "done": True}, {"text": "msvcrt", "done": False}]
    assert board.cards[3]["assignee"] == "claude-opus-5-5"   # the plan's agent
    assert board.cards[4]["assignee"] is None                 # the owner's
    assert plan_link.parse_marker(c2["description"]) == (str(plan), "v0.12.1", 2)
    assert all(p == 41777 for *_, p in board.log)
    assert any('plan_task=2' in h and 'board_card=2' in h and h.startswith('spawn_codex(') for h in out["spawn"])
    # Again: nothing new.
    again = plan_link.kickoff(str(plan), port=41777)
    assert again["created"] == 0 and again["already_on_board"] == 4 and len(board.cards) == 4


def test_kickoff_dry_run_creates_nothing(board, plan):
    out = plan_link.kickoff(str(plan), dry_run=True)
    assert out["dry_run"] and len(out["cards"]) == 4 and board.cards == {}


def test_sync_ticks_done_cards_and_moves_ticked_tasks(board, plan):
    plan_link.kickoff(str(plan))
    board.cards[3]["column"] = "done"
    board.cards[3]["assignee"] = "claude-opus-5-5"
    board.cards[1]["column"] = "doing"          # ticked in the plan, not done on the board
    out = plan_link.sync(str(plan))
    assert out["ticked_tasks"] == [3] and out["cards_moved_to_done"] == [1]
    text = plan.read_text()
    assert "- [x] A 409 carries the current file [agent: claude-opus-5-5]" in text
    assert "  - [ ] msvcrt" in text  # nothing else touched


def test_sync_follows_tasks_that_moved_in_the_plan(board, plan):
    plan_link.kickoff(str(plan))
    from powerplan import mutations as m
    m.mutate_and_save(plan, lambda p: m.add_task(p, "v0.12.1", "New first"))
    # Put the new task first so every index shifts by one.
    text = plan.read_text().replace("- [ ] New first\n", "")
    text = text.replace("**Goal:** No lost writes.\n", "**Goal:** No lost writes.\n- [ ] New first\n")
    plan.write_text(text)
    board.cards[3]["column"] = "done"
    out = plan_link.sync(str(plan))
    assert out["ticked_tasks"] == [4]
    assert "- [x] A 409 carries the current file" in plan.read_text()


def test_spawn_with_plan_takes_over_the_card_and_ticks_the_task(board, plan, monkeypatch):
    plan_link.kickoff(str(plan))
    board.log.clear()
    seen = {}

    def fake_spawn(prompt, model=None, timeout=None, working_dir=None):
        seen["prompt"] = prompt
        return AgentResult(success=True, text="done", provider="claude")

    monkeypatch.setattr(mcp_server, "default_spawn_timeout", lambda: None, raising=False)
    out = asyncio.run(mcp_server.handle_spawn(
        {"prompt": "Make the 409 carry the file", "plan": str(plan), "plan_task": 3, "board_card": 3},
        "claude", fake_spawn))
    agent_id = json.loads(out[0].text)["agent_id"]
    for _ in range(100):
        if not agent_manager.is_running(agent_id):
            break
        time.sleep(0.05)
    assert 'task 3: "A 409 carries the current file" (board card #3)' in seen["prompt"]
    assert "plan_path=" in seen["prompt"]
    names = [n for n, *_ in board.log]
    assert "card_create" not in names and "card_claim" in names
    assert board.cards[3]["column"] == "done"
    assert "- [x] A 409 carries the current file" in plan.read_text()


def test_bad_plan_args_fail_before_anything_starts(board, plan):
    out = json.loads(asyncio.run(mcp_server.handle_spawn(
        {"prompt": "x", "plan": str(plan), "plan_task": "nothing like this"}, "claude", lambda **k: None))[0].text)
    assert out["error_type"] == "PlanError"
    out = json.loads(asyncio.run(mcp_server.handle_spawn(
        {"prompt": "x", "plan": str(plan) + ".missing"}, "claude", lambda **k: None))[0].text)
    assert out["error_type"] == "PlanError"


def test_tools_are_listed_with_plan_args():
    tools = {t.name: t for t in asyncio.run(mcp_server.list_tools())}
    assert "kickoff_plan" in tools and "sync_plan" in tools
    for k in ("plan", "plan_iteration", "plan_task", "board_card"):
        assert k in tools["spawn_claude"].inputSchema["properties"]


def test_cards_kicked_off_from_a_powerscroll_plan_page_match_by_file_name(board, plan):
    it = plan_link.read_iteration(str(plan))
    board.cards[7] = {"number": 7, "title": "A 409 carries the current file", "column": "done",
                      "labels": ["v0.12.1", "plan"], "assignee": "codex-5.3",
                      "description": f"x\n\nPowerPlan: {plan.name} · v0.12.1 · task 3"}
    out = plan_link.sync(str(plan))
    assert out["ticked_tasks"] == [3]
    assert "- [x] A 409 carries the current file [agent: codex-5.3]" in plan.read_text()
    other = {"description": "PowerPlan: /elsewhere/pln_editor.md · v0.12.1 · task 3"}
    assert plan_link._cards_for([{**other, "number": 1}], it) == {}
