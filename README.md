# Newcoze MCP Server

Model Context Protocol (MCP) server aligned with Newcoze OpenAPI v1 (`docs/openapi.md`).

## Environment Variables

- `NEWCOZE_API_TOKEN` (or `COZE_API_TOKEN`): Space-bound API key (`ncz_...`).
- `NEWCOZE_API_BASE` (or `COZE_API_BASE`): Base URL of the Newcoze backend (e.g. `http://localhost:8888`).

## Exposed Tools (7)

| Tool | Underlying Endpoint |
|---|---|
| `list_workflows` | `GET /v1/workflows` |
| `get_workflow_info` | `GET /v1/workflows/:workflow_id` |
| `run_workflow` | `POST /v1/workflows/run` |
| `chat_with_workflow` | `POST /v1/workflows/chat` |
| `clear_chat_context` | `POST /v1/workflows/chat/clear` |
| `list_datasets` | `GET /v1/datasets` |
| `retrieve_dataset` | `POST /v1/datasets/retrieve` |
