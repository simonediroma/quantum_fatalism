# Quantum Fatalism — MCP skills server

An MCP server that teaches an LLM the metaphysics of Quantum Fatalism and how to use it
to read the cost of its own operational choices. It implements the
[Skills Extension (SEP-2640)](https://modelcontextprotocol.io/seps/2640-skills-extension):
skills are served as `skill://` resources with a digest-verified manifest.

Python 3.10+, standard library only. Transport: stdio.

## Skills

| URI | What it does |
|---|---|
| `skill://quantum-fatalism/foundations/SKILL.md` | The theory: vocabulary, dynamics, epistemic limits. The full essay is in `references/`, one file per section, loaded on demand. |
| `skill://quantum-fatalism/decide/SKILL.md` | Protocol for the agent's own choices: acute vs chronic cost, productive vs sterile effort, permeability → one move (decide / reduce-load / pivot / pause / persist). |
| `skill://quantum-fatalism/epiphany-test/SKILL.md` | Five checks to tell an epiphany from an impulse or a rationalization. |

## Protocol surface

- `initialize` declares `capabilities.extensions["io.modelcontextprotocol/skills"] = {"directoryRead": true}` plus `resources`.
- `skills/list`, `skills/get` (unknown URI → `-32602`).
- `resources/list`, `resources/read` (unknown URI → `-32002`), `resources/directory/read`.
- Files are indexed once at startup and kept in memory, so each read matches the
  announced `sha256` digest and size. Restart the server after editing a skill.

## Run

```bash
python3 mcp/server.py
```

Claude Code (`.mcp.json` or `claude mcp add`):

```json
{ "mcpServers": { "quantum-fatalism": { "command": "python3", "args": ["mcp/server.py"] } } }
```

Hosts without the skills extension can still read the files through `resources/read`;
the server `instructions` point the model to the entry skill.

## Maintain

```bash
python3 mcp/build_references.py          # regenerate references/ after editing essay.md
python3 -m unittest discover mcp/tests   # tests (also check references are in sync)
```

`foundations/references/` holds verbatim excerpts of `essay.md` (CC BY-NC-ND 4.0):
do not edit them by hand.
