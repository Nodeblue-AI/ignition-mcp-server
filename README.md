# ignition-mcp-server

> An MCP server that lets an AI agent read Ignition projects: tags, views, scripts, alarms, and queries. It can also read live values from a gateway.

[![PyPI](https://img.shields.io/pypi/v/ignition-mcp-server.svg)](https://pypi.org/project/ignition-mcp-server/)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](https://github.com/Nodeblue-AI/ignition-mcp-server/blob/main/LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![MCP](https://img.shields.io/badge/protocol-MCP-green.svg)](https://modelcontextprotocol.io/)

> Built by [Nodeblue](https://www.nodeblue.ai), an independent applied research lab. [Nexus](https://www.nodeblue.ai/nexus), our research system for understanding control systems, was first built on these connectors.

### The Nodeblue open-source connectors

| Connector | What it does |
|---|---|
| [studio5000-mcp-server](https://github.com/Nodeblue-AI/studio5000-mcp-server) | Rockwell/Allen-Bradley Studio 5000 — parse L5X exports: tags, UDTs, routines, AOIs, cross-references |
| **ignition-mcp-server** (this repo) | Ignition SCADA — views, scripts, tags, UDTs, alarms, live gateway read/write |
| [bridge-mcp-server](https://github.com/Nodeblue-AI/bridge-mcp-server) | Correlates Ignition SCADA tags with Studio 5000 PLC logic end-to-end |

---

## What This Does

`ignition-mcp-server` connects AI agents (Claude, GPT, local LLMs) to your Ignition SCADA projects via the [Model Context Protocol](https://modelcontextprotocol.io/). It gives the AI structured access to:

- **Tags**: browse tag hierarchies, filter by folder path, see data types and values
- **Perspective Views**: read component trees, bindings, event handlers, and styles
- **Scripts**: read project library scripts and gateway event scripts with scope info
- **UDTs**: list and inspect User Defined Type definitions with member details
- **Alarm Pipelines**: read alarm notification configurations with stages, profiles, and transitions
- **Named Queries**: read SQL query definitions with parameters, database targets, and types
- **Live Tag Read/Write**: read tag values on a running Ignition gateway via WebDev; writes are opt-in (`--enable-writes`)
- **Script Execution**: run Python scripts on the gateway in gateway scope (opt-in, `--enable-writes`)
- **Tag History**: query historical tag data with time range filtering

Works with both **Ignition 8.1+ project exports** (`.zip` files) and **8.3+ filesystem-based projects** (direct directory access).

## Why This Exists

An Ignition project spreads its behavior across tags, views, scripts, alarm pipelines, and named queries. We wanted to find out whether an agent can answer questions about a project when it can read each of those directly.

This server parses them with ordinary code and returns them as structured data. The model's explanation can still be wrong, so check it against the project.

It works offline from a project folder or export. The gateway connection is optional, and writes are off by default.

---

## Installation

```bash
pip install ignition-mcp-server
```

Requires Python 3.10+.

To install from source instead:

```bash
git clone https://github.com/Nodeblue-AI/ignition-mcp-server.git
cd ignition-mcp-server
pip install .
```

---

## Quick Start

### stdio (local)

```bash
ignition-mcp-server
```

### SSE (remote — server on one machine, agent on another)

```bash
ignition-mcp-server --transport sse --port 8080
```

### With live gateway connection

```bash
ignition-mcp-server --gateway-url https://my-gateway:8088 --gateway-username admin --gateway-password changeme
```

This enables the read-only live tools: `read_tag` and `get_history`. Requires the [WebDev module](https://www.docs.inductiveautomation.com/docs/8.1/ignition-modules/web-dev) on the gateway with API endpoints configured (see [Gateway Setup](#gateway-setup) below).

> ⚠️ **Live writes are disabled by default.** `write_tag` and `execute_script` can change values on a running SCADA system and actuate real equipment. To enable them, you must explicitly opt in with `--enable-writes`:
>
> ```bash
> ignition-mcp-server --gateway-url https://my-gateway:8088 --enable-writes
> ```
>
> Only do this against non-production gateways, or when you fully understand what the connected AI agent is allowed to touch.

---

## Configuration

Install the package first, then add it to the tool you use.

### Claude Code

```bash
claude mcp add ignition -- ignition-mcp-server
```

### Codex

```bash
codex mcp add ignition -- ignition-mcp-server
```

### Grok Build

```bash
grok mcp add ignition -- ignition-mcp-server
```

### Cursor and Claude Desktop

Add to `~/.cursor/mcp.json` for Cursor, or `claude_desktop_config.json` for Claude Desktop:

```json
{
  "mcpServers": {
    "ignition": {
      "command": "ignition-mcp-server",
      "args": []
    }
  }
}
```

### VS Code (GitHub Copilot)

Add to `.vscode/mcp.json` in your workspace:

```json
{
  "servers": {
    "ignition": {
      "type": "stdio",
      "command": "ignition-mcp-server",
      "args": []
    }
  }
}
```

Any other client that supports MCP over stdio can run the `ignition-mcp-server` command directly.

### With a live gateway

Add the gateway flag after the command. For example, in Claude Code:

```bash
claude mcp add ignition -- ignition-mcp-server --gateway-url https://my-gateway:8088
```

In a JSON config, put the flag in `args`:

```json
"args": ["--gateway-url", "https://my-gateway:8088"]
```

### SSE (remote)

Start the server on your engineering workstation. It has no login of its own, so keep it on a network you trust:

```bash
ignition-mcp-server --transport sse --host 0.0.0.0 --port 8080
```

Connect from any MCP client using the SSE URL: `http://<host>:8080/sse`

---

## Available Tools

### `ping`
Health check. Returns `"pong"`.

### `get_tags(project_path, tag_path?, provider?, tags_file?)`
Browse tags in the project. Optionally filter by folder path and tag provider.

```
get_tags("/path/to/project", "Pumps/P101")
get_tags("/path/to/project", "", "edge")
```

Returns tag names, types, data types, values, and documentation.

### `list_tag_providers(project_path)`
List all tag provider names in the project (e.g. `default`, `edge`, `MQTT`).

### `list_views(project_path)`
List all Perspective view paths in the project.

### `get_view(project_path, view_path)`
Get a Perspective view's component tree with bindings and events.

```
get_view("/path/to/project", "Overview")
```

Returns component hierarchy, property bindings, and event handler counts.

### `list_scripts(project_path)`
List all scripts with their scope (gateway, client, all).

### `get_script(project_path, script_path)`
Get the source code of a project script.

```
get_script("/path/to/project", "ignition/script-python/utils")
```

### `list_udts(project_path, tags_file?)`
List all UDT (User Defined Type) definition names.

### `get_udt(project_path, udt_name?, tags_file?)`
Get UDT definition(s) with member details, parameters, and documentation.

```
get_udt("/path/to/project", "Motor_UDT")
```

### `list_alarms(project_path)`
List all alarm pipeline names in the project.

### `get_alarm(project_path, pipeline_name)`
Get an alarm pipeline's configuration including stages, notification profiles, and transitions.

```
get_alarm("/path/to/project", "MainAlarmPipeline")
```

Returns pipeline stages with type (delay, notification), notification profile names, contact info, consolidation periods, and transition counts.

### `list_named_queries(project_path)`
List all named query names in the project.

### `get_named_query(project_path, query_name)`
Get a named query's SQL, parameters, database connection, and type (Query vs Update).

```
get_named_query("/path/to/project", "GetActiveFaults")
```

Returns the SQL text, parameter definitions with data types and defaults, target database, and description.

### `read_tag(tag_path)`
Read the current value of one or more tags from a live gateway. Comma-separate for multiple tags.

```
read_tag("[default]Pumps/P101/Speed")
read_tag("[default]Pumps/P101/Speed, [default]Pumps/P101/Running")
```

Requires `--gateway-url` at startup.

### `write_tag(tag_path, value)`
Write a value to a tag on a live gateway. Handles boolean/numeric coercion automatically.

```
write_tag("[default]Pumps/P101/Speed", "1800")
```

**Disabled by default.** Requires `--gateway-url` **and** `--enable-writes` at startup.

### `execute_script(code)`
Execute a Python script on the Ignition gateway in gateway scope.

```
execute_script("system.tag.readBlocking(['[default]Pumps/P101/Speed'])")
```

**Disabled by default.** Requires `--gateway-url` **and** `--enable-writes` at startup.

### `get_history(tag_path, start, end)`
Query historical tag data from the gateway's historian.

```
get_history("[default]Pumps/P101/Speed", "2026-04-12T00:00:00Z", "2026-04-12T12:00:00Z")
```

Requires `--gateway-url` at startup.

---

## Supported Project Formats

| Format | How to Use |
|---|---|
| **Project directory** (8.1+ or 8.3+) | Point `project_path` to the project folder containing `project.json` |
| **Project export** (`.zip`) | Point `project_path` to the `.zip` file exported from Ignition Gateway or Designer |
| **8.3 filesystem** | Point to `data/projects/<ProjectName>/` on the Gateway |

---

## Exporting Tags

Ignition keeps tags on the gateway, so a project export doesn't include them. `get_tags`, `list_udts`, and `get_udt` need a separate tag export.

In the Designer's Tag Browser, open **More Options** and choose **Export Tags** to get a JSON file ([Ignition docs](https://www.docs.inductiveautomation.com/docs/8.1/platform/tags/exporting-and-importing-tags)). Then either pass it as `tags_file`, or save it next to the project as `tags.json` or `<project>-tags.json` and it will be found automatically.

UDT definitions are exported separately from the UDT Definitions tab.

---

## Example Conversation

Using the [sample project](https://github.com/Nodeblue-AI/ignition-mcp-server/tree/main/tests/fixtures/sample-project) in this repo:

```
You: Who gets notified when an alarm goes through the main pipeline?

Agent calls: get_alarm("/projects/sample-project", "MainAlarmPipeline")

Agent: It waits 30 seconds, then emails operators@example.com through
the PlantEmail profile. After that there's an escalation stage that
texts the supervisors group through PlantSMS.

You: Where does the active faults list come from?

Agent calls: get_named_query("/projects/sample-project", "GetActiveFaults")

Agent: It's a query against the PlantHistorian database. It reads the
active_faults table, filters by the area you pass in, and sorts
newest first.

You: What does the Motor_UDT look like?

Agent calls: get_udt("/projects/sample-project", "Motor_UDT")

Agent: Motor_UDT has 3 members:
- Running (Boolean): motor running status
- Faulted (Boolean): motor fault status
- Speed_RPM (Float4): motor speed in RPM
```

---

## Gateway Setup

The live tools (`read_tag`, `write_tag`, `execute_script`, `get_history`) require the [WebDev module](https://www.docs.inductiveautomation.com/docs/8.1/ignition-modules/web-dev) on your Ignition gateway with the following REST endpoints:

| Endpoint | Method | Purpose |
|---|---|---|
| `/system/webdev/api/tags/read` | POST | Read tag values |
| `/system/webdev/api/tags/write` | POST | Write tag values |
| `/system/webdev/api/script/run` | POST | Execute gateway scripts |
| `/system/webdev/api/history/query` | POST | Query tag history |

Example WebDev Python resource for `/api/tags/read`:

```python
def doPost(request, session):
    import json
    body = json.loads(request["data"])
    paths = body.get("tagPaths", [])
    values = system.tag.readBlocking(paths)
    return {
        "json": [
            {"path": str(v.path), "value": v.value, "quality": str(v.quality)}
            for v in values
        ]
    }
```

See the [Ignition WebDev docs](https://www.docs.inductiveautomation.com/docs/8.1/ignition-modules/web-dev) for full setup instructions.

---

## Roadmap

### v0.2 — Alarms & Named Queries ✅
- [x] `list_alarms` / `get_alarm` — parse alarm pipeline configurations
- [x] `list_named_queries` / `get_named_query` — parse SQL named queries with parameters

### v0.3 — Live Gateway Interaction ✅
- [x] `read_tag(tag_path)` / `write_tag(tag_path, value)` — live tag interaction via Ignition WebDev module
- [x] `execute_script(code)` — run scripts on the gateway
- [x] `get_history(tag_path, start, end)` — query tag history

### v0.4 — Cross-Platform Intelligence ✅
- [x] Cross-reference Ignition tags with Studio 5000 L5X PLC logic via [bridge-mcp-server](https://github.com/Nodeblue-AI/bridge-mcp-server)
- [x] "This alarm fires when tag X goes true — here's the PLC logic that drives X"
- [x] OPC item path extraction (`opcItemPath`, `opcServer`) in tag summaries

### v0.5 — Write Safety Gate ✅
- [x] `write_tag` / `execute_script` disabled by default — opt in with `--enable-writes`
- [x] Safety warnings in tool descriptions and CLI help

### v0.6: Separate Tag Exports ✅
- [x] `tags_file` on `get_tags`, `list_udts`, and `get_udt`
- [x] View bindings include their tag path

### Maintenance
- [x] PyPI publication (`pip install ignition-mcp-server`)
- [ ] New Ignition version format support as releases come out
- [ ] Bug fixes and edge cases from real project exports — [issues welcome](https://github.com/Nodeblue-AI/ignition-mcp-server/issues)

If a project doesn't parse correctly, please open an issue with a small, anonymized sample.

---

## Where This Fits

This connector reads one Ignition project and, optionally, its gateway. It doesn't see the PLC logic behind the tags. [bridge-mcp-server](https://github.com/Nodeblue-AI/bridge-mcp-server) adds that for Studio 5000.

The larger question we're working on is whether a machine can understand a control system as a whole, across vendors, and cite where each answer came from. That work is [Nexus](https://www.nodeblue.ai/nexus), and it's ongoing. You can read more about [the research](https://www.nodeblue.ai/research), and we're glad to [compare notes](https://www.nodeblue.ai/contact).

---

## Development

```bash
git clone https://github.com/Nodeblue-AI/ignition-mcp-server.git
cd ignition-mcp-server
pip install -e .
pip install pytest
pytest tests/ -v
```

### Project Structure

```
src/ignition_mcp_server/
├── __init__.py
├── __main__.py          # CLI entry point (stdio/SSE, gateway config)
├── server.py            # FastMCP server with all 17 tool definitions
├── project_source.py    # Read from .zip or directory (LRU-cached)
├── gateway_client.py    # HTTP client for live Ignition WebDev API
└── parsers/
    ├── tags.py          # Tag hierarchy parser (multi-provider)
    ├── views.py         # Perspective view parser
    ├── scripts.py       # Script discovery and reader
    ├── udts.py          # UDT definition parser
    ├── alarms.py        # Alarm pipeline parser
    └── named_queries.py # Named query parser

tests/
├── test_server.py       # Parsers, project sources, error handling
├── test_gateway.py      # Live gateway tools + write gating with mock HTTP server
└── fixtures/
    ├── sample-project/  # Synthetic Ignition project (directory)
    └── sample-project.zip
```

---

## Contributing

Contributions welcome. This is an open-source project under MIT license.

If you have real Ignition project exports you can share (or anonymized versions), those are especially valuable for testing edge cases.

---

## License

[MIT](https://github.com/Nodeblue-AI/ignition-mcp-server/blob/main/LICENSE)

---

<p align="center">
  <i>Built by <a href="https://www.nodeblue.ai">Nodeblue</a>, the lab behind <a href="https://www.nodeblue.ai/nexus">Nexus</a>.</i>
</p>
