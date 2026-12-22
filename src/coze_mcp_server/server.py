import os
import sys
from typing import Any, Dict, List, Optional

from cozepy import (  # type: ignore
    COZE_CN_BASE_URL,
    AsyncCoze,
    AsyncTokenAuth,
    ChatEventType,
    ChatInputMessage,
    DatasetFormatType,
    PublishStatus,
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
        api_base = os.getenv("NEWCOZE_API_BASE") or os.getenv("COZE_API_BASE") or COZE_CN_BASE_URL
        api_token = os.getenv("NEWCOZE_API_TOKEN") or os.getenv("COZE_API_TOKEN") or ""

        for idx, val in enumerate(sys.argv):
            if val in ("--newcoze-api-base", "--coze-api-base") and idx + 1 < len(sys.argv):
                api_base = sys.argv[idx + 1]
            elif val in ("--newcoze-api-token", "--coze-api-token") and idx + 1 < len(sys.argv):
                api_token = sys.argv[idx + 1]
            elif val.startswith("--newcoze-api-base="):
                api_base = val.split("--newcoze-api-base=", 1)[1]
            elif val.startswith("--coze-api-base="):
                api_base = val.split("--coze-api-base=", 1)[1]
            elif val.startswith("--newcoze-api-token="):
                api_token = val.split("--newcoze-api-token=", 1)[1]
            elif val.startswith("--coze-api-token="):
                api_token = val.split("--coze-api-token=", 1)[1]

        return Config(api_base=api_base, api_token=api_token)


class NewcozeServer:
    def __init__(self, api_base: str, api_token: str):
        self.coze = AsyncCoze(auth=AsyncTokenAuth(token=api_token), base_url=api_base)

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
        async for event in self.coze.workflows.chat.stream(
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
    publish_status: str = "published_online",
    page_num: int = 1,
    page_size: int = 20,
) -> Dict[str, Any]:
    page = await server.coze.workflows.list(
        workflow_mode=WorkflowMode(workflow_mode) if workflow_mode else None,
        publish_status=PublishStatus(publish_status) if publish_status else None,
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
    info = await server.coze.workflows.retrieve(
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
    res = await server.coze.workflows.runs.create(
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
    res = await server.coze.workflows.chat.clear(
        conversation_id=unwrap_id(conversation_id),
        workflow_id=unwrap_id(workflow_id) if workflow_id else None,
    )
    return res.model_dump(exclude_none=True)


@mcp.tool(description="List knowledge datasets in the current API key workspace")
async def list_datasets(
    name: Optional[str] = None,
    format_type: Optional[int] = None,
    page_num: int = 1,
    page_size: int = 20,
) -> Dict[str, Any]:
    page = await server.coze.datasets.list(
        name=name,
        format_type=DatasetFormatType(format_type) if format_type is not None else None,
        page_num=page_num,
        page_size=page_size,
    )
    return {
        "total_count": page.total,
        "dataset_list": [item.model_dump() for item in page.items],
    }


@mcp.tool(description="Retrieve relevant chunks from one or more knowledge datasets")
async def retrieve_dataset(
    dataset_ids: List[str],
    query: str,
    search_type: str = "hybrid",
    top_k: int = 5,
    min_score: float = 0.5,
    enable_rerank: bool = False,
    document_ids: Optional[List[str]] = None,
) -> Dict[str, Any]:
    res = await server.coze.datasets.retrieve(
        dataset_ids=[unwrap_id(d) for d in dataset_ids],
        query=query,
        search_type=SearchType(search_type),
        top_k=top_k,
        min_score=min_score,
        enable_rerank=enable_rerank,
        document_ids=[unwrap_id(d) for d in document_ids] if document_ids else None,
    )
    return res.model_dump(exclude_none=True)
