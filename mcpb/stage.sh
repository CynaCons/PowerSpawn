#!/usr/bin/env bash
# Copies the MCP server into $1, the folder bundle.mjs packs. Run from the repository root.
set -euo pipefail
mkdir "$1/powerspawn"
cp ./*.py models.json "$1/powerspawn/"
cp -r providers "$1/powerspawn/providers"
find "$1" -name __pycache__ -prune -exec rm -rf {} +
cp LICENSE README.md "$1/"
printf 'from powerspawn.mcp_server import run\n\nrun()\n' > "$1/main.py"
# The bundle is run in place, never built: only the dependencies are installed.
python3 - "$1/pyproject.toml" <<'PY'
import json
import sys
import tomllib

project = tomllib.load(open("pyproject.toml", "rb"))["project"]
extras = project["optional-dependencies"]
deps = project["dependencies"] + extras["channel"] + extras["plan"]
with open(sys.argv[1], "w") as out:
    out.write('[project]\nname = "powerspawn-bundle"\nversion = "0"\n')
    out.write(f'requires-python = "{project["requires-python"]}"\n')
    out.write(f"dependencies = {json.dumps(deps)}\n\n[tool.uv]\npackage = false\n")
PY
