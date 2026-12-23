## Setting up the environment

create a virtual environment:

```shell
python -m venv ./.venv
```

activate the virtual environment:

```shell
source ./.venv/bin/activate
```

We use [uv](https://docs.astral.sh/uv/) to manage dependencies, you can install it by:

```shell
python -m pip install uv
```

And then install dependencies:

```shell
uv sync
```

> `uv.lock` is intentionally absent: the `newcoze` SDK is not published to PyPI yet, so no
> valid lock file can be generated. Run `uv lock` once the package is published.

## Pre Commit

```shell
pre-commit install
```

## Configuration

The SDK does not embed any endpoint, so the API base has to be provided explicitly:

| Setting | Environment variable | CLI flag |
|---------|----------------------|----------|
| API base | `NEWCOZE_API_BASE` | `--newcoze-api-base` |
| API token | `NEWCOZE_API_TOKEN` | `--newcoze-api-token` |

`NEWCOZE_API_BASE` is required; the server refuses to start without it.

## Dev MCP Server

start the MCP dev server:

```shell
export NEWCOZE_API_BASE=https://your-newcoze-host
export NEWCOZE_API_TOKEN=your_newcoze_token
mcp dev src/newcoze_mcp_server/server.py
```

## Prod MCP Server

```shell
uvx newcoze-mcp-server --newcoze-api-base=https://your-newcoze-host --newcoze-api-token=your_newcoze_token
```
