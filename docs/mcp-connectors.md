# MCP connectors for Claude Code

Project-level servers are declared in `/.mcp.json`. They are optional tooling for
interactive investigation; the pipeline itself does not depend on them.

| Server | Purpose | Status when this was added |
| --- | --- | --- |
| `materials-project` | Search/fetch Materials Project records (`mpmcp`, shipped in `mp-api[mcp]`, Python >= 3.12) | Launch verified (`mpmcp --help`); live tool calls not tested |
| `openalex` | Literature search and citation traversal (hosted MCP) | Not reachable from the cloud environment until `mcp.openalex.org` is allowed; REST API at `api.openalex.org` works |
| `playwright` | Browser interaction/testing | Package exists on npm; not exercised |
| `context7` | Current library documentation | Package exists on npm; needs `context7.com` egress; not exercised |

## Policy

- Connectors must not bypass the existing distinctions: the ML phonon screen is
  diagnostic and excluded from candidate ranking.
- Literature found through OpenAlex goes into a review queue (DOI, sample identity,
  pressure, temperature range, method, exact location; unknown stays unknown).
  It never updates training labels without the project's review gate.

## Keys

`MP_API_KEY` is read from the environment (same variable the pipeline uses). In
cloud sessions the proxy injects it for `api.materialsproject.org`; locally,
export a real 32-character key. Never commit keys.

## Not included

- Aster MCP (`npx -y aster-mission-mcp`) belongs to the asteroid-planner repo.
- Zotero, SciX, Weights & Biases, Hugging Face: they need personal accounts/tokens;
  add only when a concrete workflow needs them.

## Correction of 2026-12-09: the Materials Project server did not start in cloud sessions

The table above records the `materials-project` launch as verified. That check
ran `mpmcp --help` by hand, not through Claude Code, and so did not see how
Claude Code starts the server. Claude Code's own logs of this server in this
container (`/root/.cache/claude-cli-nodejs/-home-user-RT-SuperConductor/mcp-logs-materials-project/`)
hold 39 starts, all in one session, from 2026-12-02 to 2026-12-09. None
connected. There are no logs of earlier sessions.

- 28 starts ended `CONNECTION_CLOSED` on mp-api's error "Valid API keys are 32
  characters". Four more logged that error only 27 to 29 s after the start;
  Claude Code restarted the server, and the restart ended at the 30 s limit
  (`CONNECT_TIMEOUT`).
  `.mcp.json` set `"MP_API_KEY": "${MP_API_KEY}"`. When a variable is unset and
  has no default, Claude Code passes the literal text `${MP_API_KEY}`
  (13 characters), and `mp-api` raises at startup for any key that is neither
  empty nor 32 characters long. This environment sets no `MP_API_KEY` variable
  (whether it ever did is not known), so earlier cloud sessions very likely
  failed the same way.
- 7 starts ended at Claude Code's default startup limit of 30 s
  (`CONNECT_TIMEOUT`) before any key error. In three of them `uv` logged that it
  had installed packages (two after downloading some), and the server had still
  not answered at 30 s. The other four logged nothing in 30 s but a `uv`
  warning, and their cause is not known. In all, 11 of the 39 starts ended at
  the 30 s limit.
- Fix, two parts:
  - `"MP_API_KEY": "${MP_API_KEY:-}"` in `.mcp.json`. Unset, it expands to an
    empty string, which `mp-api` accepts with a warning. Locally, an exported key
    is still used as before.
  - `.claude/settings.json` sets `MCP_TIMEOUT` to 90000 ms. A settings `env`
    applies to the whole Claude Code process (`MCP_TIMEOUT=90000` now appears in
    this session's shell), so the limit covers every MCP server, not only this
    project's. The Claude Code docs also tie `MCP_TIMEOUT` to the per-request
    timer of HTTP, SSE and claude.ai connector servers [Likely; not tested].
- Checked in the cloud container on 2026-12-09, mp-api 0.47.2 (FastMCP 4.2.8):
  - Claude Code's own health check (`claude mcp list`, in a scratch `HOME`)
    reported the old line `Failed to connect — CONNECTION_CLOSED` and the
    fixed line `Connected`. That was with the `uv` cache already filled and
    with an empty one. The empty-cache run, including the download, took 18 s
    for the two servers together.
  - A probe server showed the two expansions: the old line gave it the
    13-character literal, the fixed line an empty string.
  - A stand-in server that waits 40 s before starting `mpmcp` failed the
    health check at the default limit and connected with `MCP_TIMEOUT=90000`,
    set either in the shell or in a project `.claude/settings.json`.
  - One live `fetch` of silicon (`mp-149`) returned its record with an empty
    key and with a dummy 32-character key. A network secret for
    `api.materialsproject.org` is stored on this environment. A review on the
    same day got data from the API with no key at all, so these checks do not
    show whether the stored key is used or the API answers without one.
- The change takes effect in the next session; servers are read at startup.
- Guard: `tests/test_mcp_config.py` fails when a variable reference in
  `.mcp.json` is not of the form `${VAR:-default}`, when an `env` value uses
  `$VAR`, or when `.claude/settings.json` sets `MCP_TIMEOUT` below 60 s or not
  at all. It does not start servers. See footnote F31 in `AGENTS.md`.
- Not known: whether 90 s is enough for the eleven starts that reached 30 s,
  and whether an interactive session reads `MCP_TIMEOUT` from project
  settings before it starts servers as `claude mcp list` does.
- Also seen, not changed here: scripts that read `MP_API_KEY` themselves (for
  example `scripts/rank_candidates.py`) treat an unset variable as having no
  key and skip Materials Project, as these checks suggest they need not in
  cloud sessions.
- The `openalex` row above still holds: `mcp.openalex.org` is refused by this
  environment's proxy. The claude.ai OpenAlex connector works in its place.

## Update of 2026-12-10: the fix confirmed in a new session

- In the next session, Claude Code's log of the server shows
  `Starting connection with timeout of 90000ms` and `Successfully connected
  (transport: stdio) in 15715ms`, and the server's tools were listed. A live
  `fetch` of silicon (`mp-149`) through those tools returned its record.
- That answers the second "Not known" above: an interactive session reads
  `MCP_TIMEOUT` from `.claude/settings.json` before it starts servers. This
  start took under 30 s, so it does not show whether 90 s is needed.
