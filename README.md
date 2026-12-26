# Newcoze MCP Server

Model Context Protocol (MCP) server aligned with Newcoze OpenAPI v1 (`docs/openapi.md`).

## Environment Variables

- `NEWCOZE_API_TOKEN` (or `COZE_API_TOKEN`): Space-bound API key (`ncz_...`).
- `NEWCOZE_API_BASE` (or `COZE_API_BASE`): Base URL of the Newcoze backend (e.g. `http://localhost:8888`).

## Exposed Tools (8)

| Tool | Underlying Endpoint |
|---|---|
| `list_workflows` | `GET /v1/workflows` |
| `get_workflow_info` | `GET /v1/workflows/:workflow_id` |
| `run_workflow` | `POST /v1/workflows/run` |
| `chat_with_workflow` | `POST /v1/workflows/chat` |
| `clear_chat_context` | `POST /v1/workflows/chat/clear` |
| `list_datasets` | `GET /v1/datasets` |
| `retrieve_dataset` | `POST /v1/datasets/retrieval` |
| `list_dataset_versions` | `GET /v1/datasets/:dataset_id/versions` |

## Knowledge Tool Parameters

- `list_datasets`: optional `name`, `page_num` (default 1), `page_size` (default 20, max 100).
- `retrieve_dataset`: `datasets` (list of `{"dataset_id": "...", "version": "latest" | "vX.Y.Z"}`, 1..20 items, `version` defaults to `"latest"` and `"draft"` is forbidden), `query`, `search_type` (`hybrid`/`semantic`/`full_text`, default `hybrid`), `top_k` (1..50, default 5), `min_score` (default `0.0`), `enable_rerank` (default `False`).
- `list_dataset_versions`: required `dataset_id` (numeric string), optional `page_num` (default 1), `page_size` (default 20); returns `versions` and `total_count` for active released versions only.
