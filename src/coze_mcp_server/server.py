import os
import sys
from typing import List, Union

from cozepy import (  # type: ignore
    AsyncCoze,
    AsyncTokenAuth,
    COZE_CN_BASE_URL,
    Message,
    ChatEventType,
    Voice,
    User,
    Workspace,
)
from mcp.server import FastMCP  # type: ignore
from pydantic import BaseModel  # type: ignore


class Config(BaseModel):
    api_token: str
    api_base: str

    @staticmethod
    def build():
        api_base = os.getenv("COZE_API_BASE") or COZE_CN_BASE_URL
        api_token = os.getenv("COZE_API_TOKEN") or ""

        for idx, val in enumerate(sys.argv):
            if val == "--coze-api-base" and idx + 1 < len(sys.argv):
                api_base = sys.argv[idx + 1]
            elif val == "--coze-api-token" and idx + 1 < len(sys.argv):
                api_token = sys.argv[idx + 1]
            elif val.startswith("--coze-api-base="):
                api_base = val.split("--coze-api-base=")[1]
            elif val.startswith("--coze-api-token="):
                api_token = val.split("--coze-api-token=")[1]

        return Config(
            api_base=api_base,
            api_token=api_token,
        )


class CozeServer(object):
    def __init__(self, api_base: str, api_token: str):
        self.coze = AsyncCoze(auth=AsyncTokenAuth(token=api_token), base_url=api_base)

    async def workflow_chat(self, workflow_id: str, content: str) -> str:
        conversation = await self.coze.conversations.create()
        stream = self.coze.workflows.chat.stream(
            workflow_id=str(workflow_id),
            additional_messages=[Message.build_user_question_text(content)],
            conversation_id=conversation.id,
        )
        msg = ""
        async for event in stream:
            if event.event == ChatEventType.CONVERSATION_MESSAGE_DELTA:
                msg += event.message.content
        return msg


mcp = FastMCP("coze-mcp")
conf = Config.build()
server = CozeServer(conf.api_base, conf.api_token)


def wrap_id(model: Union[BaseModel, List[BaseModel]], field: str = "id"):
    if isinstance(model, list):
        res = []
        for item in model:
            v = item.model_dump()
            v[field] = "id:" + v[field]
            res.append(v)
        return res

    v = model.model_dump()
    v[field] = "id:" + v[field]
    return v


def unwrap_id(value: str) -> str:
    if value and value.startswith("id:"):
        return str(value[3:])
    return str(value)


@mcp.tool(description="get self user info")
async def get_me() -> User:
    return await server.coze.users.me()


@mcp.tool(description="list coze workspaces")
async def list_workspaces() -> List[Workspace]:
    res = await server.coze.workspaces.list()
    items = [item async for item in res]
    return wrap_id(items)  # type: ignore


@mcp.tool(description="chat with workflow")
async def chat_with_workflow(
    workflow_id: str,
    content: str,
) -> str:
    return await server.workflow_chat(
        workflow_id=unwrap_id(workflow_id),
        content=content,
    )


@mcp.tool(description="list my all voice")
async def list_voices() -> List[Voice]:
    res = await server.coze.audio.voices.list()
    items = [item async for item in res]
    return wrap_id(items, "voice_id")  # type: ignore
