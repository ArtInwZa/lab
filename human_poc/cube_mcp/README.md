# cube_mcp

An MCP server that gives an AI client two tools for the Cube views in `../cubes/`. The client is the agent, for example Claude Code. This folder is not the agent.

```text
Claude Code (agent)
      │  MCP over stdin/stdout
      ▼
server.py   tools: list_views, query
      │
cube_api.py   signs a JWT with the Cube API secret
      │  REST  GET /meta, POST /load
      ▼
Cube :4000  ──►  views: sales, payments_overview  ──►  DuckDB (dbt marts)
```

## Tools

| Tool | Cube endpoint | Use |
| --- | --- | --- |
| `list_views` | `GET /v1/meta` | Returns only views, with the names, types and descriptions of each measure and dimension. |
| `query` | `POST /v1/load` | Runs one query. Member names come from `list_views`. The default limit is 100 rows. |

The view and measure descriptions in `../cubes/model/` are the prompt for the agent. A good description gives a better answer.

## Files

| Path | Content |
| --- | --- |
| `server.py` | MCP server, tool definitions and the instructions for the client |
| `cube_api.py` | Cube REST client, query schemas and error handling |
| `settings.yaml` | Cube URL, time-outs, row limit |
| `.env.example` | `CUBE_MCP_CUBE_API_SECRET`. It must be the same as `CUBEJS_API_SECRET` in `../cubes/.env`. |

## Run

1. Start Cube. Refer to `../cubes/README.md`.
2. Copy the secret file:

   ```bash
   cp -n .env.example .env
   ```

3. Register the server in Claude Code. Run this from the repository root:

   ```bash
   claude mcp add cube -- uv --directory "$PWD/human_poc/cube_mcp" run server.py
   ```

4. Ask Claude Code a question, for example "What is the net revenue by product category this year?".

`uv --directory` sets the working directory, so the server finds `settings.yaml` and `.env`.

## Limits

- The server has no tenant isolation. Each token has the same empty security context.
- Do not use the development secret outside this lab. It is shorter than 32 bytes, and PyJWT shows a warning for it.
