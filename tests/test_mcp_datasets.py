import asyncio
import os
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

# Config.build() 在模块 import 时读取环境变量，必须先于 import newcoze_mcp_server.server 设置。
os.environ.setdefault("NEWCOZE_API_BASE", "http://127.0.0.1:18888")
os.environ.setdefault("NEWCOZE_API_TOKEN", "test-only-token")

from newcoze_mcp_server import server as srv  # noqa: E402


class _FakeResp:
    def __init__(self, data):
        self._data = data

    def model_dump(self, exclude_none=True):
        return dict(self._data)


class _FakePageItem:
    def model_dump(self):
        return {"dataset_id": "1000001", "name": "FAQ", "latest_version": "v1.0.0"}


def test_list_datasets_has_no_format_type():
    mock_list = AsyncMock(return_value=SimpleNamespace(total=1, items=[_FakePageItem()]))
    with patch.object(srv.server.client.datasets, "list", new=mock_list):
        out = asyncio.run(srv.list_datasets(name="FAQ"))
    assert out["total_count"] == 1
    assert out["dataset_list"][0]["latest_version"] == "v1.0.0"
    kwargs = mock_list.await_args.kwargs
    assert "format_type" not in kwargs
    assert kwargs == {"name": "FAQ", "page_num": 1, "page_size": 20}


def test_list_dataset_versions_passes_dataset_id():
    payload = {"versions": [{"version": "v1.0.0"}], "total_count": 1}
    mock_lv = AsyncMock(return_value=_FakeResp(payload))
    with patch.object(srv.server.client.datasets, "list_versions", new=mock_lv):
        out = asyncio.run(srv.list_dataset_versions("id:1000001"))
    assert out == payload
    kwargs = mock_lv.await_args.kwargs
    assert kwargs["dataset_id"] == "1000001"


def test_retrieve_dataset_normalizes_version_and_defaults():
    mock_ret = AsyncMock(return_value=_FakeResp({"chunks": [], "resolved": []}))
    with patch.object(srv.server.client.datasets, "retrieve", new=mock_ret):
        out = asyncio.run(
            srv.retrieve_dataset(datasets=[{"dataset_id": "1000001"}], query="hi")
        )
    assert out == {"chunks": [], "resolved": []}
    kwargs = mock_ret.await_args.kwargs
    assert kwargs["datasets"] == [{"dataset_id": "1000001", "version": "latest"}]
    assert kwargs["min_score"] == 0.0
    assert "dataset_ids" not in kwargs


@pytest.mark.parametrize(
    "bad_kwargs",
    [
        {"datasets": [{"dataset_id": "1000001", "version": "draft"}], "query": "hi"},
        {"datasets": [{"dataset_id": "1000001", "version": "1.0.0"}], "query": "hi"},
        {
            "datasets": [{"dataset_id": "1000001"}],
            "query": "hi",
            "search_type": "hybrid",
            "min_score": 0.5,
            "enable_rerank": False,
        },
        {"datasets": [{"dataset_id": "1000001"}], "query": "hi", "top_k": 0},
        {"datasets": [], "query": "hi"},
    ],
)
def test_retrieve_dataset_invalid_inputs_raise_without_sdk_call(bad_kwargs):
    mock_ret = AsyncMock()
    with patch.object(srv.server.client.datasets, "retrieve", new=mock_ret):
        with pytest.raises(ValueError):
            asyncio.run(srv.retrieve_dataset(**bad_kwargs))
    mock_ret.assert_not_awaited()
