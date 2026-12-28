"""Smoke + contract tests for the career-ops Hermes plugin.

Follows the Hermes plugin testing pattern (references/testing-plugins.md):
  - FakeCtx with register_tool / register_command / register_hook recording
  - Plugin-loader fixture replicating hermes_cli/plugins.py _load_dir_module
  - Registration contract tests (counts, handler types)
  - Tool handler unit tests

Run from OUTSIDE the plugin dir (pytest hyphenated-directory trap):
  cd /tmp && python3 -m pytest /path/to/tests/test_career_ops.py -v
"""

from __future__ import annotations

import importlib
import importlib.util
import pathlib
import sys
import types
from typing import Any
from unittest.mock import MagicMock

import pytest


# ==========================================
# Test Doubles (per Hermes SKILL.md)
# ==========================================

class FakeCtx:
    """Test double replicating the Hermes PluginContext surface."""

    def __init__(self):
        self.tools: list[dict] = []
        self.commands: list[dict] = []
        self.hooks: list[dict] = []
        self.config: dict = {}
        self.llm = types.SimpleNamespace(
            complete=MagicMock(return_value=types.SimpleNamespace(text="fake llm response"))
        )

    def register_tool(self, name: str, toolset: str, schema: dict, handler, description: str, **kwargs):
        self.tools.append({
            "name": name, "toolset": toolset, "schema": schema,
            "handler": handler, "description": description, **kwargs,
        })

    def register_command(self, name: str, handler=None, description: str = "", args_hint: str = "", **kwargs):
        self.commands.append({
            "name": name, "handler": handler,
            "description": description, "args_hint": args_hint, **kwargs,
        })

    def register_hook(self, name: str, handler=None, **kwargs):
        self.hooks.append({"name": name, "handler": handler, **kwargs})

    def dispatch_tool(self, name: str, arguments: dict[str, Any]) -> Any:
        return {"success": True, "result": "fake dispatch"}


# ==========================================
# Plugin Loader Fixture
# ==========================================

_NS_PARENT = "hermes_plugins"


@pytest.fixture
def career_ops_module():
    """Replicate the Hermes plugin loader to import career_ops."""
    plugin_dir = pathlib.Path(__file__).resolve().parent.parent
    init_file = plugin_dir / "__init__.py"

    if _NS_PARENT not in sys.modules:
        ns_pkg = types.ModuleType(_NS_PARENT)
        ns_pkg.__path__ = []
        ns_pkg.__package__ = _NS_PARENT
        sys.modules[_NS_PARENT] = ns_pkg

    slug = "career_ops"
    module_name = f"{_NS_PARENT}.{slug}"

    spec = importlib.util.spec_from_file_location(
        module_name, str(init_file),
        submodule_search_locations=[str(plugin_dir)],
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    module.__package__ = module_name
    module.__path__ = [str(plugin_dir)]
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


# ==========================================
# Registration Contract Tests
# ==========================================

def test_register_function_exists(career_ops_module):
    assert hasattr(career_ops_module, "register"), "Plugin must expose register(ctx)"
    assert callable(career_ops_module.register)


def test_register_tools_count(career_ops_module):
    ctx = FakeCtx()
    career_ops_module.register(ctx)
    # We expect 16 native tools
    assert len(ctx.tools) >= 15, f"Expected >=15 tools, got {len(ctx.tools)}: {[t['name'] for t in ctx.tools]}"


def test_register_commands_count(career_ops_module):
    ctx = FakeCtx()
    career_ops_module.register(ctx)
    # We expect 8 slash commands
    assert len(ctx.commands) >= 7, f"Expected >=7 commands, got {len(ctx.commands)}: {[c['name'] for c in ctx.commands]}"


def test_all_tools_in_career_ops_toolset(career_ops_module):
    ctx = FakeCtx()
    career_ops_module.register(ctx)
    for tool in ctx.tools:
        assert tool["toolset"] == "career_ops", f"Tool {tool['name']} not in career_ops toolset"


def test_all_tools_have_handlers_and_schemas(career_ops_module):
    ctx = FakeCtx()
    career_ops_module.register(ctx)
    for tool in ctx.tools:
        assert callable(tool["handler"]), f"Tool {tool['name']} handler not callable"
        assert isinstance(tool["schema"], dict), f"Tool {tool['name']} schema not dict"
        assert tool["description"], f"Tool {tool['name']} missing description"


def test_all_commands_have_async_handlers(career_ops_module):
    import asyncio
    ctx = FakeCtx()
    career_ops_module.register(ctx)
    for cmd in ctx.commands:
        handler = cmd["handler"]
        assert asyncio.iscoroutinefunction(handler), f"Command {cmd['name']} handler is not async"


def test_pre_llm_call_hook_registered(career_ops_module):
    ctx = FakeCtx()
    career_ops_module.register(ctx)
    hook_names = [h["name"] for h in ctx.hooks]
    assert "pre_llm_call" in hook_names, "pre_llm_call hook not registered"


def test_hooks_are_callable(career_ops_module):
    ctx = FakeCtx()
    career_ops_module.register(ctx)
    for hook in ctx.hooks:
        assert callable(hook["handler"]), f"Hook {hook['name']} handler not callable"


# ==========================================
# Tool Handler Unit Tests
# ==========================================

def test_status_tool_returns_version(career_ops_module):
    ctx = FakeCtx()
    career_ops_module.register(ctx)
    status_tool = next(t for t in ctx.tools if t["name"] == "career_ops_status")
    result = status_tool["handler"]({}, ctx)
    assert "version" in result
    assert result["status"] == "online"


def test_list_profiles_returns_array(career_ops_module):
    ctx = FakeCtx()
    career_ops_module.register(ctx)
    tool = next(t for t in ctx.tools if t["name"] == "career_ops_list_profiles")
    result = tool["handler"]({}, ctx)
    assert "profiles" in result
    assert isinstance(result["profiles"], list)


# ==========================================
# Hygiene Tests (per SKILL.md)
# ==========================================

def test_no_banned_vendor_strings(career_ops_module):
    """Plugin source must not contain trademarked vendor names."""
    import inspect
    src = inspect.getsource(career_ops_module)
    banned = ["antigravity", "gemini-cli", "oauth-token"]
    for word in banned:
        assert word not in src.lower(), f"Banned string '{word}' found in plugin source"


def test_register_is_idempotent(career_ops_module):
    """register(ctx) must be safe to call twice (fast, no side effects)."""
    ctx1 = FakeCtx()
    ctx2 = FakeCtx()
    career_ops_module.register(ctx1)
    career_ops_module.register(ctx2)
    assert len(ctx1.tools) == len(ctx2.tools)
    assert len(ctx1.commands) == len(ctx2.commands)
