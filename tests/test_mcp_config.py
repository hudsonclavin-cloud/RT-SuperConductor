"""Checks of the project MCP config, `.mcp.json`, and of the startup limit in `.claude/settings.json`.

Claude Code expands only `${VAR}` and `${VAR:-default}` (https://code.claude.com/docs/en/mcp).
When VAR is unset and has no default, the server gets the literal text `${VAR}`; any other
form (`${VAR-}`, `${VAR }`, `$VAR`) reaches it unexpanded, with no warning. `mp-api` refuses
any key that is neither empty nor 32 characters long, so `"${MP_API_KEY}"` made the
Materials Project server exit at startup in cloud sessions, where the variable is unset.
Other starts ran past Claude Code's default startup limit of 30 s (AGENTS.md, footnote F31).

These tests read the files only. Whether a server starts is checked with
`claude mcp list`, which no test runs.
"""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MCP_JSON = ROOT / ".mcp.json"
SETTINGS_JSON = ROOT / ".claude" / "settings.json"

OPENING = re.compile(r"\$\{")
# The only form accepted: a name, then `:-` and a default, closed by `}`.
WITH_DEFAULT = re.compile(r"\$\{[A-Za-z_][A-Za-z0-9_]*:-[^}]*\}")
# `$VAR` without braces is passed as literal text; it is checked in `env` values only,
# because an argument may be a shell script that expands it itself.
UNBRACED = re.compile(r"\$[A-Za-z_]")


def unsafe_refs(node, path="mcpServers"):
    """Yield (path, text) for each reference Claude Code would pass on as literal text when unset."""
    if isinstance(node, dict):
        for key, value in node.items():
            yield from unsafe_refs(value, f"{path}.{key}")
    elif isinstance(node, list):
        for index, value in enumerate(node):
            yield from unsafe_refs(value, f"{path}[{index}]")
    elif isinstance(node, str):
        for match in OPENING.finditer(node):
            if not WITH_DEFAULT.match(node, match.start()):
                yield path, node[match.start():match.start() + 40]
        if ".env." in path:
            for match in UNBRACED.finditer(node):
                yield path, node[match.start():match.start() + 40]


def test_every_variable_reference_has_a_default():
    config = json.loads(MCP_JSON.read_text())
    found = list(unsafe_refs(config.get("mcpServers", {})))
    assert not found, (
        "these references reach the server as literal text when the variable is unset: "
        f"{found}; write ${{VAR:-}} or ${{VAR:-value}}"
    )


def test_check_flags_the_forms_that_break_a_server():
    # The line as it stood before the fix of 2026-12-09, and forms Claude Code does not expand,
    # so the check above cannot pass vacuously.
    for bad in ("${MP_API_KEY}", "${MP_API_KEY-}", "${MP_API_KEY }", "${mp.key}", "$MP_API_KEY", "x${MP_API_KEY}"):
        config = {"materials-project": {"env": {"MP_API_KEY": bad}}}
        assert list(unsafe_refs(config)), bad
    for good in ("${MP_API_KEY:-}", "${MP_API_KEY:-abc}", "plain"):
        config = {"materials-project": {"env": {"MP_API_KEY": good}}}
        assert list(unsafe_refs(config)) == [], good
    # A shell script in the arguments may use $VAR itself.
    assert list(unsafe_refs({"s": {"args": ["-c", "echo $HOME"]}})) == []


def test_materials_project_key_defaults_to_empty():
    # Empty is the one value mp-api accepts besides a real 32-character key.
    config = json.loads(MCP_JSON.read_text())
    assert config["mcpServers"]["materials-project"]["env"]["MP_API_KEY"] == "${MP_API_KEY:-}"


def test_startup_limit_is_raised():
    # Claude Code waits 30 s for a server by default; some starts of the Materials Project
    # server took longer (F31). The project setting gives every server 90 s.
    settings = json.loads(SETTINGS_JSON.read_text())
    assert int(settings["env"]["MCP_TIMEOUT"]) >= 60000
