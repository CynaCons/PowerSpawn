"""
Configuration Settings Provider

Centralizes configuration loading from environment variables and files.
Prioritizes api_keys.json (workspace .powerspawn/, user config dir, package dir)
over environment variables.
"""

import json
import os
import sys
from pathlib import Path
from typing import Any, Optional

from .paths import PACKAGE_DIR, config_candidates


def _read_json(path: Path) -> Optional[Any]:
    """Parse a JSON file, or return None if it is missing or invalid."""
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:
        # stderr: stdout is the MCP stdio channel.
        print(f"Warning: Failed to load {path}: {e}", file=sys.stderr)
        return None

class Settings:
    def __init__(self):
        self._api_keys = {}
        self._models = {}
        self._load_api_keys()
        self._load_models()

    def _load_api_keys(self):
        """Load API keys from api_keys.json files (workspace > user config > package)."""
        for key_file in reversed(config_candidates("api_keys.json")):
            data = _read_json(key_file)
            if isinstance(data, dict):
                self._api_keys.update(data)

    def _load_models(self):
        """Load the packaged models.json, then overlay user/workspace overrides.

        An override file only needs the providers (and aliases, effort levels or
        effort models) it changes.
        """
        self._models = _read_json(PACKAGE_DIR / "models.json") or {}
        if not self._models:
            print("Warning: models.json not found. Using empty model registry.", file=sys.stderr)
        for override in reversed(config_candidates("models.json")[:-1]):
            for provider, cfg in (_read_json(override) or {}).items():
                base = self._models.setdefault(provider, {"aliases": {}})
                base.setdefault("aliases", {}).update(cfg.get("aliases", {}))
                if "default" in cfg:
                    base["default"] = cfg["default"]
                if "effort" in cfg:
                    effort = base.setdefault("effort", {})
                    if "levels" in cfg["effort"]:
                        effort["levels"] = cfg["effort"]["levels"]
                    effort.setdefault("models", {}).update(cfg["effort"].get("models", {}))

    def get_api_key(self, provider: str) -> Optional[str]:
        """
        Get API key for a provider.
        Priority: 1. api_keys.json, 2. Env Vars (checking aliases)
        """
        provider_key_map = {
            "grok": ["XAI_API_KEY", "GROK_API_KEY", "X_API_KEY"],
            "gemini": ["GEMINI_API_KEY", "GOOGLE_API_KEY", "GOOGLE_AI_KEY"],
            "mistral": ["MISTRAL_API_KEY"],
        }
        
        possible_vars = provider_key_map.get(provider.lower(), [])
        
        # 1. Check file cache
        for var_name in possible_vars:
            if var_name in self._api_keys:
                return self._api_keys[var_name]
                
        # 2. Check environment variables
        for var_name in possible_vars:
            val = os.getenv(var_name)
            if val:
                return val
                
        return None

    def get_model_alias(self, provider: str, model_name: Optional[str]) -> str:
        """
        Resolve a model alias to its full name for a specific provider.
        If model_name is None, returns the default model for that provider.
        """
        provider_config = self._models.get(provider.lower(), {})
        
        if not model_name:
            return provider_config.get("default", model_name)
            
        aliases = provider_config.get("aliases", {})
        return aliases.get(model_name, model_name)
    
    def effort_levels(self, provider: str, model: Optional[str] = None) -> list[str]:
        """The effort levels `model` (alias, full id, or None for the default) takes.

        A model with its own list in models.json takes those (an empty list: none).
        Any other model takes every level of its provider, except on Cursor, where
        only a model with listed variants takes effort.
        """
        effort = self._models.get(provider, {}).get("effort", {})
        # Without a model, Codex runs the account's own default, not the registry's.
        if model or provider != "codex":
            resolved = self.get_model_alias(provider, model)
            models = effort.get("models", {})
            if resolved in models:
                return list(models[resolved])
            if provider == "cursor":
                return []
        return self.provider_effort_levels(provider)

    def provider_effort_levels(self, provider: str) -> list[str]:
        """Every effort level the provider knows."""
        return list(self._models.get(provider, {}).get("effort", {}).get("levels", []))

    def effort_variant(self, provider: str, model: str, level: str) -> Optional[str]:
        """The model name that runs `model` at `level`, where effort is part of the name (Cursor)."""
        variants = self._models.get(provider, {}).get("effort", {}).get("models", {}).get(model)
        return variants.get(level) if isinstance(variants, dict) else None

    def get_model_list(self, provider: str) -> list[str]:
        """Get list of available aliases for a provider."""
        provider_config = self._models.get(provider.lower(), {})
        return list(provider_config.get("aliases", {}).keys())

# Seconds a CLI worker (spawn_claude, spawn_codex, ...) may run before PowerSpawn
# kills its process tree. 0 = no limit, the default: a worker on PowerChannel can
# wait hours for an answer, and a fixed limit killed long coding tasks. Set
# POWERSPAWN_TIMEOUT (or pass timeout) to get the kill timer back, e.g. against a
# CLI that wedges (see proc.py).
DEFAULT_SPAWN_TIMEOUT = 0


def default_spawn_timeout() -> int:
    """The timeout a CLI spawn gets when the caller passes none.

    POWERSPAWN_TIMEOUT overrides DEFAULT_SPAWN_TIMEOUT; 0 (or "off"/"none") turns
    the limit off. An unparseable value falls back to the default.
    """
    raw = (os.getenv("POWERSPAWN_TIMEOUT") or "").strip().lower()
    if not raw:
        return DEFAULT_SPAWN_TIMEOUT
    if raw in ("0", "off", "none", "no", "false"):
        return 0
    try:
        return max(0, int(float(raw)))
    except ValueError:
        print(f"Warning: POWERSPAWN_TIMEOUT={raw!r} is not a number of seconds; "
              f"using {DEFAULT_SPAWN_TIMEOUT}.", file=sys.stderr)
        return DEFAULT_SPAWN_TIMEOUT


# Singleton instance
settings = Settings()
