# PowerSpawn — TODO

Small loose ends that are not plan iterations. Plan work lives in [PLAN.md](PLAN.md).

## Cleanup
- [ ] **Remove the `CURSOR_AGENT_BIN` env-var shim** in `providers/cursor.py`.
      Added 2026-07-05 as a temporary workaround for a local Cursor CLI install
      at `%LOCALAPPDATA%\cursor-agent\agent.cmd` that wasn't on PATH. Once
      `cursor-agent` is reliably on PATH on all target machines, drop the env
      override and go back to a bare `CURSOR_BIN = "cursor-agent"`.

## Effort (v1.20.0): confirm on a signed-in machine
Built from the providers' docs; none of these calls were made against a real service.
- [ ] claude, codex, copilot, grok: one spawn with `effort`; codex also a resume with it.
      Check that codex takes the value in single quotes on Windows.
- [ ] copilot: which model takes which level (then list them in `models.json`).
- [ ] cursor: which models have level variants in `cursor-agent --list-models`; add them to
      `models.json` (only `gemini-4-argon-high` is listed, and it is an Argon slug).
- [ ] opencode: `-m provider/model#variant` with `opencode run` on the installed version
      (v1 docs show `--variant` instead).
- [ ] gemini-cli: with a real key. The settings alias was checked against CLI 0.74.1 and a
      local fake API for 3.1 Pro, 3.8 Flash and 4 Carbon.
- [ ] gemini, grok-api, mistral: one call each; mistral also with search on.
- [ ] gemini-cli with `channel`: CLI 0.74.1 skips the temporary system defaults file that
      `channel.py` writes (not owned by root), so the PowerChannel MCP is likely not loaded.

## Model registry — confirm against a signed-in CLI
The December 2026 refresh (v1.18.0) took its ids from the providers' public docs:
OpenAI's model list and Codex models page, GitHub's Copilot changelog, Google's
Gemini API model list, xAI's release notes and Grok Build's model page.
Still worth confirming on a signed-in machine:
- [ ] copilot: `gpt-6.3-astra`, `claude-fable-5.2`, `gemini-4-carbon` / `-hydrogen` with `copilot --model`.
- [ ] cursor: `claude-fable-5.2`, `gpt-6.3-astra`, `gemini-4-carbon` with `cursor-agent --model`.
- [ ] grok: `grok models` lists `grok-4.7` on the current CLI (now the default).
- [ ] gemini-cli: Gemini 4 ids with an API-key Gemini CLI.
- [ ] mistral: pinned versioned IDs (currently anchored on `-latest` aliases for safety).
