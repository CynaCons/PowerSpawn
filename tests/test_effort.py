"""Effort level per agent (docs/srs/SRS-effort.md, SRS-EFF-001..009)."""
import asyncio
import json
import os
import sys
import types
from pathlib import Path

import pytest

from PowerSpawn import mcp_server
from PowerSpawn.config import settings
from PowerSpawn.providers.types import AgentResult

# agent_type -> (model that takes "high", provider key in models.json)
PROVIDERS = {
    "claude": ("sonnet", "claude"),
    "codex": ("sol", "codex"),
    "copilot": ("sonnet-not-listed", "copilot"),
    "cursor": ("demo", "cursor"),
    "gemini_cli": ("gemini-3.8-flash", "gemini-cli"),
    "grok": ("grok-4.7", "grok"),
    "opencode": ("opencode/demo", "opencode"),
    "gemini": ("carbon", "gemini"),
    "grok_api": ("grok-4.7", "grok-api"),
    "mistral": ("mistral-small-4", "mistral"),
}


# What the fake CLI prints, where "out" would not read as success.
OUTPUT = {
    "claude": json.dumps({"type": "result", "subtype": "success", "result": "ok"}),
    "opencode": json.dumps({"type": "text", "part": {"text": "ok"}}),
}


def _logs(monkeypatch, module):
    seen = {}
    monkeypatch.setattr(module, "log_spawn_start", lambda **kw: seen.update(kw) or "sid")
    monkeypatch.setattr(module, "log_spawn_complete", lambda *a, **kw: None)
    return seen


def _module(agent_type):
    import importlib
    return importlib.import_module(f"PowerSpawn.providers.{agent_type}")


def _cursor_demo(monkeypatch):
    models = dict(settings._models["cursor"].get("effort", {}).get("models", {}))
    models["demo"] = {"high": "demo-high"}
    monkeypatch.setitem(settings._models["cursor"], "effort",
                        {"levels": ["low", "medium", "high"], "models": models})


def _ns(**kw):
    return types.SimpleNamespace(**kw)


class Capture:
    """Run one provider against fakes and record what it sends."""

    def __init__(self, monkeypatch, tmp_path, agent_type):
        self.agent_type = agent_type
        self.module = _module(agent_type)
        self.model = PROVIDERS[agent_type][0]
        self.cwd = tmp_path
        self.sent = {}
        self.log = _logs(monkeypatch, self.module)
        if agent_type == "cursor":
            _cursor_demo(monkeypatch)
        getattr(self, f"_fake_{agent_type}", self._fake_cli)(monkeypatch)

    def run(self, effort=None, model=None, **kw):
        self.sent = {}
        if effort is not None:
            kw["effort"] = effort
        if self.agent_type not in ("gemini", "grok_api", "mistral"):
            kw.setdefault("working_dir", str(self.cwd))
        spawn = getattr(self.module, f"spawn_{self.agent_type}")
        self.result = spawn("task", model=model or self.model, **kw)
        return self.sent

    def _fake_cli(self, monkeypatch):
        def fake(cmd, cwd=None, timeout=None, stdin_text=None, env=None, **_):
            cmd = list(cmd)
            if "--prompt-file" in cmd:  # a new temp path on every run
                cmd[cmd.index("--prompt-file") + 1] = "<prompt>"
            path = Path(cwd) / ".gemini" / "settings.json"
            self.sent.update(cmd=cmd, stdin=stdin_text,
                             settings=json.loads(path.read_text()) if path.is_file() else None,
                             env=env)
            return 0, OUTPUT.get(self.agent_type, "out"), "", False
        monkeypatch.setattr(self.module, "run_captured", fake)
        if self.agent_type == "opencode":
            monkeypatch.setattr(self.module.powerboard, "start_card", lambda *a, **k: (None, None))
            monkeypatch.setattr(self.module.powerboard, "agent_name", lambda n: "oc")

    def _fake_codex(self, monkeypatch):
        capture = self

        class Proc:
            pid = 1

            def __init__(self, cmd, **kw):
                capture.sent.update(cmd=list(cmd))
                self.stdin = _ns(write=lambda x: None, close=lambda: None)
                self.stdout = iter([json.dumps({"type": "item.completed", "item": {
                    "type": "agent_message", "text": "ok"}}) + "\n"])

            def wait(self):
                return 0

            def poll(self):
                return 0

        monkeypatch.setattr(self.module.subprocess, "Popen", Proc)

    def _fake_gemini(self, monkeypatch):
        fake_types = types.ModuleType("google.genai.types")
        for name in ("Tool", "GoogleSearch", "GenerateContentConfig", "ThinkingConfig", "HttpOptions"):
            setattr(fake_types, name, lambda _name=name, **kw: {"_": _name, **kw})
        genai = types.ModuleType("google.genai")
        genai.types = fake_types
        google = types.ModuleType("google")
        google.genai = genai
        for name, mod in (("google", google), ("google.genai", genai), ("google.genai.types", fake_types)):
            monkeypatch.setitem(sys.modules, name, mod)

        def create(model, config):
            self.sent.update(model=model, config=config)
            return _ns(send_message=lambda p: _ns(text="ok", usage_metadata=None))

        monkeypatch.setattr(self.module, "_get_client", lambda timeout=None: _ns(chats=_ns(create=create)))

    def _fake_grok_api(self, monkeypatch):
        def create(**kw):
            self.sent.update(kw)
            return _ns(choices=[_ns(message=_ns(content="ok"))], usage=None)

        monkeypatch.setattr(self.module, "_get_client",
                            lambda: _ns(chat=_ns(completions=_ns(create=create))))

    def _fake_mistral(self, monkeypatch):
        def create(**kw):
            self.sent.update(kw)
            return _ns(id="a")

        client = _ns(beta=_ns(agents=_ns(create=create),
                              conversations=_ns(start=lambda **kw: _ns(outputs=[], usage=None))))
        monkeypatch.setattr(self.module, "_get_client", lambda timeout=None: client)
        monkeypatch.delitem(sys.modules, "mistralai", raising=False)


def _add(cmd_before, at_flag, *extra):
    """cmd_before with `extra` inserted after the value of `at_flag`."""
    i = cmd_before.index(at_flag) + 2
    return cmd_before[:i] + list(extra) + cmd_before[i:]


def _without(cmd, *extra):
    """cmd with the run of arguments `extra` removed (it must be there once)."""
    n = len(extra)
    hits = [i for i in range(len(cmd)) if cmd[i:i + n] == list(extra)]
    assert len(hits) == 1, f"{extra} not found once in {cmd}"
    return cmd[:hits[0]] + cmd[hits[0] + n:]


# The setting each CLI gets for "high".
FLAGS = {
    "claude": ["--effort", "high"],
    "codex": ["-c", "model_reasoning_effort='high'"],
    "copilot": ["--reasoning-effort", "high"],
    "grok": ["--reasoning-effort", "high"],
}


def _assert_only_effort_differs(agent_type, plain, with_effort):
    if agent_type in FLAGS:
        assert _without(with_effort["cmd"], *FLAGS[agent_type]) == plain["cmd"]
    elif agent_type in ("cursor", "opencode"):
        flag, old, new = {"cursor": ("--model", "demo", "demo-high"),
                          "opencode": ("-m", "opencode/demo", "opencode/demo#high")}[agent_type]
        expected = list(plain["cmd"])
        assert expected[expected.index(flag) + 1] == old
        expected[expected.index(flag) + 1] = new
        assert with_effort["cmd"] == expected
    elif agent_type == "gemini_cli":
        assert with_effort["cmd"] == plain["cmd"] and plain["settings"] is None
        alias = with_effort["settings"]["modelConfigs"]["customAliases"]["gemini-3.8-flash"]
        assert alias["modelConfig"]["generateContentConfig"]["thinkingConfig"] == {"thinkingLevel": "HIGH"}
    elif agent_type == "gemini":
        config = dict(with_effort["config"])
        assert config.pop("thinking_config") == {"_": "ThinkingConfig", "thinking_level": "HIGH"}
        assert config == plain["config"] and with_effort["model"] == plain["model"]
    elif agent_type == "grok_api":
        sent = dict(with_effort)
        assert sent.pop("extra_body") == {"reasoning_effort": "high"}
        assert sent == plain
    elif agent_type == "mistral":
        sent = dict(with_effort, completion_args=dict(with_effort["completion_args"]))
        assert sent["completion_args"].pop("reasoning_effort") == "high"
        assert sent == plain


@pytest.mark.parametrize("agent_type", PROVIDERS)
def test_srs_eff_002_no_effort_leaves_the_call_as_before(monkeypatch, tmp_path, agent_type):
    cap = Capture(monkeypatch, tmp_path, agent_type)
    plain = cap.run()
    with_effort = cap.run("high")
    assert cap.result.success, cap.result.error
    blob = json.dumps(plain, default=str).lower()
    for word in ("--effort", "reasoning_effort", "reasoning-effort", "thinking", "#high", "demo-high"):
        assert word not in blob
    _assert_only_effort_differs(agent_type, plain, with_effort)


@pytest.mark.parametrize("agent_type", PROVIDERS)
def test_srs_eff_003_provider_gets_the_documented_form(monkeypatch, tmp_path, agent_type):
    cap = Capture(monkeypatch, tmp_path, agent_type)
    plain = cap.run()
    _assert_only_effort_differs(agent_type, plain, cap.run("high"))
    assert "effort high" in cap.log["model"]


def test_srs_eff_003_claude_flag(monkeypatch, tmp_path):
    cmd = Capture(monkeypatch, tmp_path, "claude").run("max")["cmd"]
    assert cmd[cmd.index("--effort") + 1] == "max"


def test_srs_eff_003_codex_config_goes_before_resume(monkeypatch, tmp_path):
    cap = Capture(monkeypatch, tmp_path, "codex")
    cmd = cap.run("ultra", session_id="th", resume=True)["cmd"]
    assert cmd.index("model_reasoning_effort='ultra'") < cmd.index("resume")


def test_srs_eff_003_opencode_replaces_a_variant_in_the_model(monkeypatch, tmp_path):
    cap = Capture(monkeypatch, tmp_path, "opencode")
    cmd = cap.run("low", model="opencode/demo#max")["cmd"]
    assert cmd[cmd.index("-m") + 1] == "opencode/demo#low"


def test_srs_eff_003_cursor_without_a_variant_is_an_error(monkeypatch, tmp_path):
    cap = Capture(monkeypatch, tmp_path, "cursor")
    assert cap.run("low") == {}  # no process
    assert not cap.result.success and "demo" in cap.result.error


def test_srs_eff_003_mistral_old_sdk_is_refused_not_ignored(monkeypatch, tmp_path):
    cap = Capture(monkeypatch, tmp_path, "mistral")
    old = types.ModuleType("mistralai")
    old.Mistral = object  # only the 1.x SDK has it at the top level
    monkeypatch.setitem(sys.modules, "mistralai", old)
    assert cap.run("high") == {}
    assert not cap.result.success and "2.1" in cap.result.error


# -- Gemini CLI: the temporary project settings file ---------------------------

def test_srs_eff_003_gemini_cli_settings_are_restored(monkeypatch, tmp_path):
    cap = Capture(monkeypatch, tmp_path, "gemini_cli")
    cap.run("low")
    assert not (tmp_path / ".gemini").exists()  # it did not exist before

    path = tmp_path / ".gemini" / "settings.json"
    path.parent.mkdir()
    original = ('{"ui": {"theme": "x"}, "modelConfigs": {"customAliases": '
                '{"gemini-3.8-flash": {"modelConfig": {"model": "mine"}}, "other": {}}}}')
    path.write_text(original)
    seen = cap.run("low")["settings"]
    assert seen["ui"] == {"theme": "x"} and "other" in seen["modelConfigs"]["customAliases"]
    assert path.read_text() == original


def test_srs_eff_003_gemini_cli_covers_the_custom_tools_model(monkeypatch, tmp_path):
    cap = Capture(monkeypatch, tmp_path, "gemini_cli")
    aliases = cap.run("medium", model="gemini-3.1-pro")["settings"]["modelConfigs"]["customAliases"]
    for name in ("gemini-3.1-pro-preview", "gemini-3.1-pro-preview-customtools"):
        assert aliases[name]["modelConfig"]["model"] == name
        assert aliases[name]["extends"] == "chat-base-3"


def test_srs_eff_003_gemini_cli_combines_with_the_channel(monkeypatch, tmp_path):
    from PowerSpawn import channel
    cap = Capture(monkeypatch, tmp_path, "gemini_cli")
    monkeypatch.setattr(channel, "current_worker", lambda: _ns(channel="feat", warnings=[]))
    monkeypatch.setattr(channel, "server_command", lambda: ["powerchannel-mcp"])
    seen = {}

    def fake(cmd, cwd=None, env=None, **_):
        defaults = json.loads(Path(env["GEMINI_CLI_SYSTEM_DEFAULTS_PATH"]).read_text())
        project = json.loads((Path(cwd) / ".gemini" / "settings.json").read_text())
        seen.update(servers=defaults["mcpServers"], aliases=project["modelConfigs"]["customAliases"])
        return 0, "out", "", False

    monkeypatch.setattr(cap.module, "run_captured", fake)
    cap.run("high")
    assert "powerchannel" in seen["servers"] and "gemini-3.8-flash" in seen["aliases"]


def test_srs_eff_003_gemini_cli_refuses_a_second_level_in_the_same_folder(monkeypatch, tmp_path):
    cap = Capture(monkeypatch, tmp_path, "gemini_cli")
    with cap.module._effort_settings(str(tmp_path), "gemini-3.8-flash", "low"):
        assert cap.run("high") == {}
        assert not cap.result.success and "low" in cap.result.error
        assert cap.run("low")["settings"]  # the same level shares the entry
        assert (tmp_path / ".gemini" / "settings.json").is_file()
    assert not (tmp_path / ".gemini").exists()


def test_srs_eff_003_gemini_cli_refuses_what_it_cannot_apply(monkeypatch, tmp_path):
    cap = Capture(monkeypatch, tmp_path, "gemini_cli")
    monkeypatch.setattr(cap.module.Path, "home", lambda: tmp_path)
    assert cap.run("high") == {}  # Gemini CLI reads no project settings in the home folder
    assert not cap.result.success and "home" in cap.result.error
    other = tmp_path / "w"
    (other / ".gemini").mkdir(parents=True)
    (other / ".gemini" / "settings.json").write_text("{ // comment\n}")
    assert cap.run("high", working_dir=str(other)) == {}
    assert "JSON" in cap.result.error
    assert (other / ".gemini" / "settings.json").read_text() == "{ // comment\n}"


# -- The MCP tools -------------------------------------------------------------

def _call(coro):
    return json.loads(asyncio.run(coro)[0].text)


def _wait():
    mcp_server.agent_manager.wait_for_all(10)


def _fake_spawn(monkeypatch, agent_type, calls, gate=None):
    def fake(prompt, *, model=None, timeout=0, working_dir=None, session_id=None,
             resume=False, effort=None):
        calls.append(dict(model=model, effort=effort))
        if gate:
            gate.wait(5)
        return AgentResult(success=True, text="ok", session_id=session_id or "s")

    monkeypatch.setitem(mcp_server.SPAWN_FUNCS, agent_type, fake)
    return fake


def _spawn(fake, agent_type, **args):
    return _call(mcp_server.handle_spawn({"prompt": "p", **args}, agent_type, fake))


def test_srs_eff_001_every_spawn_tool_takes_effort():
    tools = {t.name: t for t in asyncio.run(mcp_server.list_tools())}
    spawns = {n: t for n, t in tools.items() if n.startswith("spawn_")}
    assert len(spawns) == 10
    for name, tool in spawns.items():
        prop = tool.inputSchema["properties"]["effort"]
        assert prop["type"] == "string" and "high" in prop["enum"], name
        assert "default" in prop["description"], name
        assert "effort" not in tool.inputSchema.get("required", []), name
    assert "effort" in tools["resume"].inputSchema["properties"]


@pytest.mark.parametrize("agent_type,model,effort,resolved,levels", [
    ("claude", "haiku-4.5", "low", "claude-haiku-4-5", "none"),
    ("claude", "sonnet-4.6", "xhigh", "claude-sonnet-4-6", "low, medium, high, max"),
    ("codex", "gpt-5.5", "max", "gpt-5.5", "low, medium, high, xhigh"),
    ("codex", "sol", "persistent", "gpt-6.2-sol", "ultra"),
    ("grok_api", "grok-4.3", "high", "grok-4.3", "none, low, medium"),
    ("mistral", None, "low", "mistral-small-latest", "none, high"),
    ("cursor", None, "high", "composer-2.5", "level"),
])
def test_srs_eff_004_unsupported_level_starts_nothing(monkeypatch, agent_type, model, effort,
                                                      resolved, levels):
    calls, registered, boards = [], [], []
    fake = _fake_spawn(monkeypatch, agent_type, calls)
    monkeypatch.setattr(mcp_server.agent_manager, "register_start",
                        lambda *a, **k: registered.append(a))
    monkeypatch.setattr(mcp_server.powerboard, "SpawnReport", lambda *a, **k: boards.append(a))
    args = {"effort": effort, "board": "b"}
    if model:
        args["model"] = model
    out = _spawn(fake, agent_type, **args)
    assert out["success"] is False and out["error_type"] == "EffortError"
    assert resolved in out["error"] and levels in out["error"]
    assert not calls and not registered and not boards


def test_srs_eff_005_unknown_model_takes_the_provider_levels(monkeypatch):
    calls = []
    fake = _fake_spawn(monkeypatch, "codex", calls)
    assert _spawn(fake, "codex", model="gpt-99", effort="high")["status"] == "running"
    _wait()
    assert calls == [{"model": "gpt-99", "effort": "high"}]
    assert _spawn(fake, "codex", model="gpt-99", effort="banana")["error_type"] == "EffortError"
    # No model: Codex runs the account's own default, not the registry's.
    assert _spawn(fake, "codex", effort="persistent")["status"] == "running"
    _wait()


def test_srs_eff_006_resume_keeps_or_overrides(monkeypatch):
    calls = []
    fake = _fake_spawn(monkeypatch, "claude", calls)
    agent_id = _spawn(fake, "claude", model="opus", effort="low")["agent_id"]
    _wait()
    for extra in ({}, {"effort": "max"}, {}):
        out = _call(mcp_server.handle_resume({"agent_id": agent_id, "prompt": "more", **extra}))
        assert "warning" not in out
        _wait()
    assert [c["effort"] for c in calls] == ["low", "low", "max", "max"]
    bad = _call(mcp_server.handle_resume({"agent_id": agent_id, "prompt": "x", "effort": "ultra"}))
    assert bad["error_type"] == "EffortError" and len(calls) == 4


def test_srs_eff_007_model_change_drops_a_level_it_cannot_take(monkeypatch):
    calls = []
    fake = _fake_spawn(monkeypatch, "claude", calls)
    agent_id = _spawn(fake, "claude", model="opus", effort="xhigh")["agent_id"]
    _wait()
    out = _call(mcp_server.handle_resume({"agent_id": agent_id, "prompt": "x", "model": "haiku-4.5"}))
    assert out["status"] == "running" and "xhigh" in out["warning"] and "effort" not in out
    _wait()
    assert calls[1] == {"model": "haiku-4.5", "effort": None}
    # It stays dropped, also back on a model that would take it.
    _call(mcp_server.handle_resume({"agent_id": agent_id, "prompt": "x", "model": "opus"}))
    _wait()
    assert calls[2]["effort"] is None
    bad = _call(mcp_server.handle_resume(
        {"agent_id": agent_id, "prompt": "x", "model": "haiku-4.5", "effort": "low"}))
    assert bad["error_type"] == "EffortError"


def test_srs_eff_008_workspace_models_json_changes_what_is_accepted(monkeypatch, tmp_path):
    from PowerSpawn.config import Settings
    monkeypatch.setenv("POWERSPAWN_WORKSPACE", str(tmp_path))
    monkeypatch.setenv("POWERSPAWN_CONFIG_DIR", str(tmp_path / "no-user-config"))
    assert Settings().effort_levels("claude", "opus-5.5") != ["low"]
    (tmp_path / ".powerspawn").mkdir()
    (tmp_path / ".powerspawn" / "models.json").write_text(json.dumps(
        {"claude": {"effort": {"models": {"claude-opus-5-5": ["low"]}}}}), encoding="utf-8")
    changed = Settings()
    assert changed.effort_levels("claude", "opus-5.5") == ["low"]
    assert changed.effort_levels("claude", "haiku-4.5") == []  # packaged entries stay
    assert "max" in changed.effort_levels("claude", "some-new-model")
    monkeypatch.setattr(mcp_server, "settings", changed)
    calls = []
    fake = _fake_spawn(monkeypatch, "claude", calls)
    assert _spawn(fake, "claude", model="opus-5.5", effort="high")["error_type"] == "EffortError"


def test_srs_eff_009_effort_is_visible(monkeypatch):
    import threading
    gate = threading.Event()
    fake = _fake_spawn(monkeypatch, "claude", [], gate)
    out = _spawn(fake, "claude", model="opus", effort="high", name="eff-shown", channel=None)
    agent_id = out["agent_id"]
    assert out["effort"] == "high"
    running = _call(mcp_server.handle_list())["running"]
    assert [a for a in running if a["id"] == agent_id][0]["effort"] == "high"
    assert _call(mcp_server.handle_result({"agent_id": agent_id}))["effort"] == "high"
    gate.set()
    _wait()
    assert _call(mcp_server.handle_result({"agent_id": agent_id}))["effort"] == "high"
    listed = _call(mcp_server.handle_list())
    for key, field in (("completed", "id"), ("resumable", "agent_id")):
        assert [a for a in listed[key] if a[field] == agent_id][0]["effort"] == "high"


def test_claude_56_aliases():
    assert settings.get_model_alias("claude", "opus-5.6") == "claude-opus-5-6"
    assert settings.get_model_alias("claude", "sonnet-5.6") == "claude-sonnet-5-6"
