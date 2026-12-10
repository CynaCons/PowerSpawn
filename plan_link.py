"""
PowerPlan <-> Agent Board <-> spawned agents.

The owner writes and reviews a plan in PowerPlan. Kick-off loads one
iteration's tasks onto an Agent Board (PowerScroll notebook board on port
41777, or standalone PowerBoard on 41778): one card per task, subtasks as its
checklist, the iteration version and work-package tag as labels. Each card
carries a marker line in its description so the link survives renames on
either side:

    PowerPlan: /abs/path/pln_x.md · v0.12.1 · task 3

A spawn given `plan` (+ `plan_task`, `board_card`) is told its plan and its
card, takes over that card instead of making a new one, and when it finishes
PowerSpawn ticks the plan task itself (free models do not reliably follow
bookkeeping instructions). `sync_plan` reconciles the two at any time: a card
in Done ticks its task, a ticked task moves its card to Done.

Plans are read and written through powerplan (`pip install powerplan-mcp`),
so every write is the same locked, surgical write the PowerPlan editor and the
powerplan MCP make. Without powerplan installed, the plan link says so and the
spawn still runs.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

from .providers import powerboard

MARKER = "PowerPlan:"
MARKER_RE = re.compile(r"^PowerPlan:\s*(?P<path>.+?)\s*·\s*(?P<version>v[\w.\-]+)\s*·\s*task\s+(?P<task>\d+)\s*$", re.M)
OWNER_RE = re.compile(r"^Owner (request|report)", re.I)
WP_RE = re.compile(r"^\[([A-Za-z0-9][A-Za-z0-9._-]*)\]\s*(.*)$")
AGENT_TAG_RE = re.compile(r"\s*\[agent:\s*([^\]]+)\]\s*$")


class PlanLinkError(Exception):
    pass


def _pp():
    try:
        from powerplan import mutations
        from powerplan.plan_parser import parse_plan_file
    except ImportError as e:  # pragma: no cover - depends on the environment
        raise PlanLinkError("the plan link needs powerplan: pip install 'powerplan-mcp>=0.12'") from e
    return mutations, parse_plan_file


def resolve(path: str) -> Path:
    p = Path(str(path or "").strip()).expanduser()
    if not str(p):
        raise PlanLinkError("plan path is required")
    if not p.is_absolute():
        p = Path.cwd() / p
    p = p.resolve()
    if not p.is_file():
        raise PlanLinkError(f"no plan at {p}")
    return p


def marker(path: Path, version: str, task: int) -> str:
    return f"{MARKER} {path} · {version} · task {task}"


def parse_marker(text: str) -> Optional[tuple[str, str, int]]:
    m = MARKER_RE.search(text or "")
    if not m:
        return None
    return m.group("path"), m.group("version"), int(m.group("task"))


def _split_agent(text: str) -> tuple[str, Optional[str]]:
    m = AGENT_TAG_RE.search(text)
    if not m:
        return text.strip(), None
    return text[: m.start()].strip(), m.group(1).strip()


@dataclass
class PlanTask:
    index: int                    # 1-based, as powerplan's complete_task(index=)
    text: str
    done: bool
    agent: Optional[str]
    subtasks: list[dict] = field(default_factory=list)

    @property
    def owner(self) -> bool:
        return bool(OWNER_RE.match(self.text))


@dataclass
class PlanIteration:
    path: Path
    plan_title: str
    plan_agent: Optional[str]
    version: str
    title: str
    wp: Optional[str]
    goal: Optional[str]
    tasks: list[PlanTask]


def read_iteration(path: str, version: Optional[str] = None) -> PlanIteration:
    _, parse_plan_file = _pp()
    p = resolve(path)
    plan = parse_plan_file(p)
    it = plan.find_iteration(version) if version else plan.current_iteration()
    if it is None:
        raise PlanLinkError(f"no iteration {version!r} in {p.name}" if version
                            else f"{p.name} has no current iteration: pass plan_iteration")
    wp, title = None, it.title
    m = WP_RE.match(title)
    if m:
        wp, title = m.group(1), m.group(2)
    tasks = []
    for i, t in enumerate(it.tasks, 1):
        text, agent = _split_agent(t.text)
        subs = [{"text": _split_agent(s.text)[0], "done": s.done} for s in getattr(t, "subtasks", [])]
        tasks.append(PlanTask(i, text, t.done, agent, subs))
    return PlanIteration(p, plan.title, getattr(plan, "agent", None), it.version, title, wp,
                         it.goal, tasks)


def find_task(it: PlanIteration, task: Any) -> PlanTask:
    """A task by 1-based index, "#3", or its text (exact, else unique substring)."""
    if task is None or str(task).strip() == "":
        raise PlanLinkError("plan_task is required")
    raw = str(task).strip().lstrip("#")
    if raw.isdigit():
        n = int(raw)
        if not 1 <= n <= len(it.tasks):
            raise PlanLinkError(f"{it.version} has {len(it.tasks)} task(s); no task {n}")
        return it.tasks[n - 1]
    exact = [t for t in it.tasks if t.text == raw]
    if len(exact) == 1:
        return exact[0]
    hits = [t for t in it.tasks if raw.lower() in t.text.lower()]
    if len(hits) == 1:
        return hits[0]
    raise PlanLinkError(f"{'no' if not hits else len(hits)} task(s) in {it.version} match {raw!r}")


def tick_task(path: Path, version: str, task: PlanTask, agent: Optional[str]) -> Optional[str]:
    """Tick one task through powerplan. Returns a warning, never raises."""
    try:
        mutations, parse_plan_file = _pp()
        cur = read_iteration(str(path), version)
        # Follow the task by its text if rows moved since the spawn started.
        hit = next((t for t in cur.tasks if t.text == task.text), None) or (
            cur.tasks[task.index - 1] if task.index <= len(cur.tasks) else None)
        if hit is None:
            return f"plan task {task.text!r} is no longer in {version}"
        if hit.done:
            return None
        mutations.mutate_and_save(path, lambda p: mutations.complete_task(
            p, version, index=hit.index, agent=powerboard.agent_name(agent) if agent else None))
        return None
    except Exception as e:
        return f"could not tick the plan task: {e}"


# ---------------------------------------------------------------------------
# Kick-off: tasks -> cards
# ---------------------------------------------------------------------------


def _column(t: PlanTask) -> str:
    if t.done:
        return "done"
    if t.owner:
        return "waiting"
    return "todo"


def card_spec(it: PlanIteration, t: PlanTask) -> dict:
    labels = [it.version] + ([it.wp] if it.wp else []) + ["plan"]
    desc = "\n".join(x for x in [
        f"{it.version} — {it.title}",
        f"Goal: {it.goal}" if it.goal else "",
        "",
        marker(it.path, it.version, t.index),
    ] if x is not None)
    assignee = None if t.owner else (t.agent or it.plan_agent)
    return {
        "title": t.text[:200],
        "description": desc,
        "column": _column(t),
        "labels": labels,
        "checklist": [{"text": s["text"][:200], "done": bool(s["done"])} for s in t.subtasks],
        "assignee": assignee or "",
    }


def _cards_for(cards: list, it: PlanIteration) -> dict[int, dict]:
    """Existing cards already linked to this plan iteration, by task index."""
    out: dict[int, dict] = {}
    for c in cards or []:
        mk = parse_marker(c.get("description") or "")
        if mk and _same_plan(mk[0], it.path) and mk[1] == it.version:
            out[mk[2]] = c
    return out


def _same_plan(marked: str, path: Path) -> bool:
    """A marker names the plan by absolute path (PowerSpawn) or by file name only
    (a PowerScroll plan page, which cannot see paths)."""
    p = Path(marked)
    if p.is_absolute() or "/" in marked or "\\" in marked:
        return p == path
    return marked == path.name


def _board_cards(me: str, board_id: str, port: Optional[int]) -> list:
    """Cards with their descriptions (board_read omits them, card_get has them)."""
    read = powerboard._call(me, [("board_read", {"boardId": board_id, "include_archived": False})], port)[0]
    cards = (read or {}).get("cards", []) if isinstance(read, dict) else []
    plan_cards = [c for c in cards if "plan" in (c.get("labels") or [])]
    if not plan_cards:
        return []
    got = powerboard._call(me, [("card_get", {"boardId": board_id, "card": c["number"]}) for c in plan_cards], port)
    out = []
    for c, full in zip(plan_cards, got):
        card = full.get("card", full) if isinstance(full, dict) else {}
        out.append({**c, "description": card.get("description", "")})
    return out


def _pick(me: str, board: Optional[str], port: Optional[int]) -> dict:
    boards = powerboard._call(me, [("board_list", {})], port)[0]
    picked = powerboard._pick_board((boards or {}).get("boards", []), board or "")
    if picked is None:
        raise PlanLinkError(f"no board named or with id {board!r}" if board else
                            "the board host has no board: create one first")
    return picked


def spawn_hint(it: PlanIteration, card: int, t: PlanTask, board_title: str, port: Optional[int]) -> str:
    agent = t.agent or it.plan_agent or "worker"
    kind = "codex" if agent.startswith("codex") else "gemini_cli" if agent.startswith("gemini") else "claude"
    port_s = f", board_port={port}" if port else ""
    return (f'spawn_{kind}(name="{agent}", prompt="<what to do>", plan="{it.path}", '
            f'plan_iteration="{it.version}", plan_task={t.index}, board="{board_title}"{port_s}, board_card={card})')


def kickoff(plan_path: str, iteration: Optional[str] = None, board: Optional[str] = None,
            port: Optional[int] = None, dry_run: bool = False, me: str = "powerspawn") -> dict:
    it = read_iteration(plan_path, iteration)
    specs = [(t, card_spec(it, t)) for t in it.tasks]
    if dry_run:
        return {"plan": str(it.path), "iteration": it.version, "dry_run": True,
                "cards": [{"task": t.index, **{k: s[k] for k in ("title", "column", "labels", "assignee")},
                           "checklist": len(s["checklist"])} for t, s in specs]}
    if not specs:
        raise PlanLinkError(f"{it.version} has no tasks to kick off")
    picked = _pick(me, board, port)
    bid = picked["id"]
    existing = _cards_for(_board_cards(me, bid, port), it)
    out, made, kept = [], 0, 0
    for t, s in specs:
        if t.index in existing:
            c = existing[t.index]
            out.append({"task": t.index, "card": c["number"], "title": s["title"], "column": c.get("column"), "new": False})
            kept += 1
            continue
        args = {"boardId": bid, "title": s["title"], "description": s["description"],
                "column": "todo" if s["column"] == "waiting" else s["column"],
                "labels": s["labels"], "checklist": s["checklist"], "assignee": s["assignee"]}
        res = powerboard._call(me, [("card_create", args)], port)[0]
        num = powerboard._number(res)
        if s["column"] == "waiting":
            powerboard._call(me, [("card_move", {"boardId": bid, "card": num, "to": "waiting",
                                                 "question": t.text[:300]})], port)
        out.append({"task": t.index, "card": num, "title": s["title"], "column": s["column"],
                    "assignee": s["assignee"] or None, "new": True})
        made += 1
    by_task = {t.index: t for t in it.tasks}
    hints = [spawn_hint(it, c["card"], by_task[c["task"]], picked.get("title", ""), port)
             for c in out if c.get("column") == "todo"]
    return {"plan": str(it.path), "iteration": it.version, "title": it.title, "board": picked.get("title"),
            "board_id": bid, "board_port": port, "created": made, "already_on_board": kept, "cards": out,
            "spawn": hints[:12]}


# ---------------------------------------------------------------------------
# Sync: Done cards tick tasks, ticked tasks move cards to Done
# ---------------------------------------------------------------------------


def sync(plan_path: str, iteration: Optional[str] = None, board: Optional[str] = None,
         port: Optional[int] = None, me: str = "powerspawn") -> dict:
    mutations, _ = _pp()
    it = read_iteration(plan_path, iteration)
    picked = _pick(me, board, port)
    bid = picked["id"]
    linked = _cards_for(_board_cards(me, bid, port), it)
    ticked, moved, cards = [], [], []
    by_index = {t.index: t for t in it.tasks}
    to_tick = []
    for idx, c in sorted(linked.items()):
        t = by_index.get(idx)
        if t is None or (t.text != (c.get("title") or "").strip() and
                         t.text[:200] != (c.get("title") or "").strip()):
            # The plan's rows moved: follow the card by its title.
            t = next((x for x in it.tasks if x.text[:200] == (c.get("title") or "").strip()), None)
        if t is None:
            cards.append({"card": c["number"], "column": c.get("column"), "task": None})
            continue
        cards.append({"card": c["number"], "column": c.get("column"), "task": t.index, "title": t.text})
        if c.get("column") == "done" and not t.done:
            to_tick.append((t, c.get("assignee")))
        elif t.done and c.get("column") != "done":
            powerboard._call(me, [("card_move", {"boardId": bid, "card": c["number"], "to": "done"})], port)
            moved.append(c["number"])
    if to_tick:
        def tick_all(plan):
            for t, who in to_tick:
                mutations.complete_task(plan, it.version, index=t.index,
                                        agent=powerboard.agent_name(who) if who else None)
        mutations.mutate_and_save(it.path, tick_all)
        ticked = [t.index for t, _ in to_tick]
    return {"plan": str(it.path), "iteration": it.version, "board": picked.get("title"),
            "ticked_tasks": ticked, "cards_moved_to_done": moved, "linked_cards": cards}


# ---------------------------------------------------------------------------
# Spawned agents: their plan brief
# ---------------------------------------------------------------------------


def agent_brief(it: PlanIteration, task: Optional[PlanTask], card: Optional[int]) -> str:
    lines = [
        "## Your plan (PowerPlan)",
        f"You work on the plan \"{it.plan_title}\" in `{it.path}`"
        + (f", run by `{it.plan_agent}`" if it.plan_agent else "") + ".",
        f"Iteration {it.version} — {it.title}" + (f" (work package {it.wp})" if it.wp else "")
        + (f". Goal: {it.goal}" if it.goal else "") + ".",
    ]
    if task is not None:
        lines.append(f"Your task is task {task.index}: \"{task.text}\"" +
                     (f" (board card #{card})" if card else "") + ".")
        if task.subtasks:
            lines.append("Its steps: " + "; ".join(("[x] " if s["done"] else "[ ] ") + s["text"] for s in task.subtasks) + ".")
        lines.append("When you finish, PowerSpawn ticks this task and closes the card for you.")
    lines += [
        "If you have the powerplan MCP tools, use them for the plan and pass "
        f"plan_path=\"{it.path}\": complete_subtask as you finish each step, add_task for "
        "follow-ups you discover. Pass the plan_version from your last result as base_version; "
        "on StaleVersion re-read and retry. Never edit the plan file by hand.",
        "",
    ]
    return "\n".join(lines) + "\n"
