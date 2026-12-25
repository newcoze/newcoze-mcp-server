import os
import re
import sys
from typing import Any, Dict, List, Optional

from newcoze import (  # type: ignore
    AsyncClient,
    AsyncTokenAuth,
    ChatEventType,
    ChatInputMessage,
    SearchType,
    WorkflowMode,
)
from mcp.server import FastMCP  # type: ignore
from pydantic import BaseModel  # type: ignore


class Config(BaseModel):
    api_token: str
    api_base: str

    @staticmethod
    def build() -> "Config":
        # The SDK does not embed any endpoint: the base url has to be set explicitly.
        api_base = os.getenv("NEWCOZE_API_BASE") or ""
        api_token = os.getenv("NEWCOZE_API_TOKEN") or ""

        for idx, val in enumerate(sys.argv):
            if val == "--newcoze-api-base" and idx + 1 < len(sys.argv):
                api_base = sys.argv[idx + 1]
            elif val == "--newcoze-api-token" and idx + 1 < len(sys.argv):
                api_token = sys.argv[idx + 1]
            elif val.startswith("--newcoze-api-base="):
                api_base = val.split("--newcoze-api-base=", 1)[1]
            elif val.startswith("--newcoze-api-token="):
                api_token = val.split("--newcoze-api-token=", 1)[1]

        if not api_base:
            raise RuntimeError(
                "NEWCOZE_API_BASE is required: the SDK does not embed any endpoint, "
                "please point it at your own Newcoze deployment"
            )

        return Config(api_base=api_base, api_token=api_token)


class NewcozeServer:
    def __init__(self, api_base: str, api_token: str):
        self.client = AsyncClient(auth=AsyncTokenAuth(token=api_token), base_url=api_base)

    async def workflow_chat(
        self,
        workflow_id: str,
        content: str,
        conversation_id: Optional[str] = None,
        parameters: Optional[Dict[str, Any]] = None,
        workflow_version: Optional[str] = None,
    ) -> Dict[str, Any]:
        chunks: List[str] = []
        resolved_conversation_id = conversation_id or ""
        async for event in self.client.workflows.chat.stream(
            workflow_id=str(workflow_id),
            message=ChatInputMessage.build_text(content),
            conversation_id=conversation_id,
            parameters=parameters,
            workflow_version=workflow_version,
        ):
            if event.chat and event.chat.conversation_id:
                resolved_conversation_id = event.chat.conversation_id
            if event.event == ChatEventType.CONVERSATION_MESSAGE_DELTA and event.message:
                chunks.append(event.message.content)
        return {
            "conversation_id": resolved_conversation_id,
            "content": "".join(chunks),
        }


mcp = FastMCP("newcoze-mcp")
conf = Config.build()
server = NewcozeServer(conf.api_base, conf.api_token)


def unwrap_id(value: str) -> str:
    if value and value.startswith("id:"):
        return str(value[3:])
    return str(value)


@mcp.tool(description="List workflows and chatflows in the current API key workspace")
async def list_workflows(
    workflow_mode: Optional[str] = None,
    page_num: int = 1,
    page_size: int = 20,
) -> Dict[str, Any]:
    page = await server.client.workflows.list(
        workflow_mode=WorkflowMode(workflow_mode) if workflow_mode else None,
        page_num=page_num,
        page_size=page_size,
    )
    return {
        "items": [item.model_dump() for item in page.items],
        "has_more": page.has_more,
    }


@mcp.tool(description="Get workflow or chatflow metadata and input/output parameter schema")
async def get_workflow_info(
    workflow_id: str,
    include_input_output: bool = True,
) -> Dict[str, Any]:
    info = await server.client.workflows.retrieve(
        workflow_id=unwrap_id(workflow_id),
        include_input_output=include_input_output,
    )
    return info.model_dump(exclude_none=True)


@mcp.tool(description="Run a published workflow synchronously")
async def run_workflow(
    workflow_id: str,
    parameters: Optional[Dict[str, Any]] = None,
    workflow_version: Optional[str] = None,
) -> Dict[str, Any]:
    res = await server.client.workflows.runs.create(
        workflow_id=unwrap_id(workflow_id),
        parameters=parameters,
        is_async=False,
        workflow_version=workflow_version,
    )
    return res.model_dump(exclude_none=True)


@mcp.tool(description="Chat with a published chatflow (auto-creates or reuses conversation_id)")
async def chat_with_workflow(
    workflow_id: str,
    content: str,
    conversation_id: Optional[str] = None,
    parameters: Optional[Dict[str, Any]] = None,
    workflow_version: Optional[str] = None,
) -> Dict[str, Any]:
    return await server.workflow_chat(
        workflow_id=unwrap_id(workflow_id),
        content=content,
        conversation_id=unwrap_id(conversation_id) if conversation_id else None,
        parameters=parameters,
        workflow_version=workflow_version,
    )


@mcp.tool(description="Clear conversation context for a chatflow by creating a new section_id")
async def clear_chat_context(
    conversation_id: str,
    workflow_id: Optional[str] = None,
) -> Dict[str, Any]:
    res = await server.client.workflows.chat.clear(
        conversation_id=unwrap_id(conversation_id),
        workflow_id=unwrap_id(workflow_id) if workflow_id else None,
    )
    return res.model_dump(exclude_none=True)


_VER_SELECTOR_RE = re.compile(r"^v(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$")


@mcp.tool(description="List knowledge datasets in the current API key workspace")
async def list_datasets(
    name: Optional[str] = None,
    page_num: int = 1,
    page_size: int = 20,
) -> Dict[str, Any]:
    if page_num < 1:
        raise ValueError("page_num must be >= 1")
    if not (1 <= page_size <= 100):
        raise ValueError("page_size must be between 1 and 100")
    page = await server.client.datasets.list(
        name=name,
        page_num=page_num,
        page_size=page_size,
    )
    return {
        "total_count": page.total,
        "dataset_list": [item.model_dump() for item in page.items],
    }


@mcp.tool(
    description=(
        "List active released versions of a knowledge dataset (only active vX.Y.Z versions are returned)"
    )
)
async def list_dataset_versions(
    dataset_id: str,
    page_num: int = 1,
    page_size: int = 20,
) -> Dict[str, Any]:
    did = unwrap_id(str(dataset_id)).strip()
    if not did.isdigit():
        raise ValueError("dataset_id must be a numeric string")
    data = await server.client.datasets.list_versions(
        dataset_id=did,
        page_num=page_num,
        page_size=page_size,
    )
    return data.model_dump(exclude_none=True)


@mcp.tool(
    description=(
        "Retrieve relevant slices from one or more knowledge datasets. "
        "datasets is a list of {dataset_id: string, version?: string} (version defaults to 'latest'; draft is forbidden). "
        "top_k is the TOTAL number of chunks across all datasets (1..50, default 5). "
        "min_score defaults to 0 and can only be non-zero for search_type='semantic' without rerank or when enable_rerank=True."
    )
)
async def retrieve_dataset(
    datasets: List[Dict[str, Any]],
    query: str,
    search_type: str = "hybrid",
    top_k: int = 5,
    min_score: float = 0.0,
    enable_rerank: bool = False,
) -> Dict[str, Any]:
    if not datasets:
        raise ValueError("datasets must be non-empty")
    if len(datasets) > 20:
        raise ValueError("at most 20 datasets per request")
    normalized = []
    for d in datasets:
        did = unwrap_id(str(d.get("dataset_id", "")).strip())
        if not did.isdigit():
            raise ValueError("each dataset_id in datasets must be a numeric string")
        ver = str(d.get("version") or "latest").strip()
        if ver != "latest" and not _VER_SELECTOR_RE.match(ver):
            raise ValueError("version must be 'latest' or 'vX.Y.Z' (draft is forbidden)")
        normalized.append({"dataset_id": did, "version": ver})

    if not (1 <= top_k <= 50):
        raise ValueError("top_k must be between 1 and 50")
    if search_type not in ("hybrid", "semantic", "full_text"):
        raise ValueError("search_type must be one of: hybrid, semantic, full_text")
    if min_score < 0 or min_score > 1:
        raise ValueError("min_score must be between 0 and 1")
    if min_score != 0.0 and not enable_rerank and search_type != "semantic":
        raise ValueError(
            "non-zero min_score is only allowed for search_type='semantic' (without rerank) or when enable_rerank=True"
        )

    res = await server.client.datasets.retrieve(
        datasets=normalized,
        query=query,
        search_type=SearchType(search_type),
        top_k=top_k,
        min_score=min_score,
        enable_rerank=enable_rerank,
    )
    return res.model_dump(exclude_none=True)

