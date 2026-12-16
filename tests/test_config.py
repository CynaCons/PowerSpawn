"""Test configuration loading."""
import os
import json
import pytest
from pathlib import Path
from PowerSpawn.config import Settings

@pytest.fixture
def mock_keys_file(tmp_path, monkeypatch):
    """Create a mock api_keys.json"""
    keys = {"grok": "test_file_key"}
    key_file = tmp_path / "api_keys.json"
    with open(key_file, "w") as f:
        json.dump({"XAI_API_KEY": "test_file_key"}, f)
    
    return key_file

def test_settings_load_priority(mock_keys_file, monkeypatch):
    """Test that file keys take priority over env vars."""
    monkeypatch.setenv("POWERSPAWN_CONFIG_DIR", str(mock_keys_file.parent))
    monkeypatch.setenv("POWERSPAWN_WORKSPACE", str(mock_keys_file.parent / "workspace"))
    monkeypatch.setenv("XAI_API_KEY", "test_env_key")

    settings = Settings()
    assert settings.get_api_key("grok") == "test_file_key"

def test_settings_env_fallback(tmp_path, monkeypatch):
    """Test fallback to env vars if no api_keys.json is found."""
    monkeypatch.setenv("MISTRAL_API_KEY", "env_mistral_key")
    monkeypatch.setenv("POWERSPAWN_CONFIG_DIR", str(tmp_path / "missing"))
    monkeypatch.setenv("POWERSPAWN_WORKSPACE", str(tmp_path))

    settings = Settings()
    assert settings.get_api_key("mistral") == "env_mistral_key"

def test_model_alias_resolution(monkeypatch):
    """Test model alias resolution."""
    # Mock models.json
    models = {
        "test_provider": {
            "default": "model-v1",
            "aliases": {
                "latest": "model-v2-beta",
                "stable": "model-v1"
            }
        }
    }
    
    monkeypatch.setattr("PowerSpawn.config.Settings._load_models", lambda self: setattr(self, "_models", models))
    
    settings = Settings()
    assert settings.get_model_alias("test_provider", "latest") == "model-v2-beta"
    assert settings.get_model_alias("test_provider", None) == "model-v1"
    assert settings.get_model_alias("test_provider", "unknown") == "unknown"


def test_codex_gpt6_astra_sol_terra_luna_aliases():
    """Live models.json exposes the Codex picker (Dec 2026): GPT-6.3 Astra, 6.2 Sol, 6.1 Terra, 6 Luna."""
    settings = Settings()
    assert settings.get_model_alias("codex", None) == "gpt-6.2-sol"
    assert settings.get_model_alias("codex", "astra") == "gpt-6.3-astra"
    assert settings.get_model_alias("codex", "gpt-6.3-astra") == "gpt-6.3-astra"
    assert settings.get_model_alias("codex", "gpt-6.2-astra") == "gpt-6.2-astra"
    assert settings.get_model_alias("codex", "sol") == "gpt-6.2-sol"
    assert settings.get_model_alias("codex", "terra") == "gpt-6.1-terra"
    assert settings.get_model_alias("codex", "tera") == "gpt-6.1-terra"
    assert settings.get_model_alias("codex", "luna") == "gpt-6-luna"
    assert settings.get_model_alias("codex", "codex") == "gpt-6.2-sol"
    # Older ids Codex still serves stay reachable by their full names
    for full in ("gpt-6.1-sol", "gpt-6-sol", "gpt-6-astra", "gpt-5.6-sol", "gpt-5.6-terra"):
        assert settings.get_model_alias("codex", full) == full
    for alias in ("astra", "sol", "terra", "luna", "gpt-6.3-astra", "gpt-6.2-sol", "gpt-6.1-terra", "gpt-6-luna"):
        assert alias in settings.get_model_list("codex")


def test_codex_retired_models_removed():
    """Models Codex retired (gpt-5.4*, gpt-5.3-codex*, older codex ids) must not be offered."""
    codex = Settings().get_model_list("codex")
    for retired in ("gpt-5.4", "gpt-5.4-mini", "gpt-5.3-codex", "gpt-5.3-codex-spark",
                    "gpt-5.2-codex", "gpt-5.1-codex", "gpt-5.1-codex-max"):
        assert retired not in codex


def test_grok_cli_defaults_to_4_7():
    """Grok CLI path defaults to grok-4.7; 4.6 and 4.5 stay selectable; legacy aliases map to the default."""
    settings = Settings()
    assert settings.get_model_alias("grok", None) == "grok-4.7"
    assert settings.get_model_alias("grok", "grok-4.6") == "grok-4.6"
    assert settings.get_model_alias("grok", "grok-4.7") == "grok-4.7"
    assert settings.get_model_alias("grok", "grok-4.5") == "grok-4.5"
    assert settings.get_model_alias("grok", "cursor-grok-4.5") == "grok-4.5"
    assert settings.get_model_alias("grok", "build") == "grok-4.7"
    assert "grok-4.7" in settings.get_model_list("grok")


def test_latest_frontier_defaults():
    """Dec 2026 refresh: Fable 5.2, GPT-6.3 Astra, Gemini 4, Copilot retirements of 14 Dec."""
    settings = Settings()
    assert settings.get_model_alias("copilot", None) == "claude-opus-5.5"
    assert settings.get_model_alias("claude", "opus-5.5") == "claude-opus-5-5"
    assert settings.get_model_alias("claude", "fable-5.1") == "claude-fable-5-1"
    assert settings.get_model_alias("grok-api", None) == "grok-4.7"
    assert settings.get_model_alias("claude", "fable-5.2") == "claude-fable-5-2"
    assert settings.get_model_alias("grok-api", "grok-build") == "grok-build"  # grok-build-0.1 ended 19 Nov
    # Gemini 4: Argon retired 15 Dec 2026 (Google reroutes it to Carbon)
    assert settings.get_model_alias("gemini", None) == "gemini-4-carbon"
    assert settings.get_model_alias("gemini", "argon") == "gemini-4-carbon"
    assert settings.get_model_alias("gemini-cli", "argon") == "gemini-4-carbon"
    assert settings.get_model_alias("gemini-cli", "gemini-4-argon") == "gemini-4-carbon"
    assert settings.get_model_alias("gemini", "gemini-flash") == "gemini-4-hydrogen"
    assert settings.get_model_alias("gemini", "neon") == "gemini-4-neon"
    assert settings.get_model_alias("gemini-cli", "gemini-4") == "gemini-4-carbon"
    assert settings.get_model_alias("gemini-cli", "gemini-flash") == "gemini-3.8-flash"
    # Copilot: GPT-6.3 Astra and Fable 5.2 offered; models retired 14 Dec 2026 gone
    copilot = settings.get_model_list("copilot")
    for current in ("gpt-6.3-astra", "gpt-6.2-sol", "claude-fable-5.2", "claude-haiku-5.5", "gemini-4-carbon"):
        assert current in copilot
    for retired in ("claude-fable-5", "claude-haiku-4.5", "gemini-3.8-flash", "gemini-4-argon", "grok-4.6", "kimi-k3"):
        assert retired not in copilot
    assert settings.get_model_alias("copilot", "claude-fable") == "claude-fable-5.2"
    assert settings.get_model_alias("cursor", "fable") == "claude-fable-5.2"
    assert settings.get_model_alias("cursor", "astra") == "gpt-6.3-astra"


def test_every_provider_default_is_offered():
    """Each provider's default must be one of its alias keys or resolved values."""
    settings = Settings()
    for provider, cfg in settings._models.items():
        aliases = cfg.get("aliases", {})
        assert cfg["default"] in set(aliases) | set(aliases.values()), provider
