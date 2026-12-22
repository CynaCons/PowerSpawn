# Profile

**Direction.** One MCP server that spawns coding agents of every provider. A
caller learns early, in plain words, when something is not supported. Nothing
is silently ignored.

**Checks.** `python -m pytest -q`. No test may need a signed-in CLI, a key or
the network: fake the process or the client.

**Conventions.**
- Model names and what they support live in `models.json`, not in the code.
- Releases happen on merge when `__version__` in `__init__.py` and both versions
  in `server.json` move together.
- What could not be tried on a signed-in machine goes into `TODO.md` and is said
  in the release notes.
