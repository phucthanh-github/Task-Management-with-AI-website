import json
from unittest.mock import AsyncMock

import httpx
import pytest
from pydantic import SecretStr

from app.agent.graph import llm_node
from app.config import settings


@pytest.mark.asyncio
@pytest.mark.parametrize("status", [200, 401, 429, 503])
async def test_groq_request_and_status_errors(monkeypatch, status):
    monkeypatch.setattr(settings, "GROQ_API_KEY", SecretStr("test-only-key"))
    monkeypatch.setattr(settings, "GROQ_MODEL", "openai/gpt-oss-120b")
    url = "https://api.groq.com/openai/v1/chat/completions"
    content = json.dumps({"calls": [{"tool": "InforTool", "parameters": {"response": "Chào bạn"}}]})
    post = AsyncMock(return_value=httpx.Response(
        status, request=httpx.Request("POST", url),
        json={"choices": [{"finish_reason": "stop", "message": {"content": content}}]}
        if status == 200 else {"error": "private details"},
    ))
    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    result = await llm_node({"messages": [{"sender": "user", "content": "Chào bạn"}], "todos": []})
    assert post.call_args.args[0] == url
    args = post.call_args.kwargs
    assert args["headers"]["Authorization"] == "Bearer test-only-key"
    assert args["json"]["model"] == "openai/gpt-oss-120b"
    assert args["json"]["response_format"] == {"type": "json_object"}
    assert "test-only-key" not in str(args["json"]) + str(result)
    assert "private details" not in str(result)
    reply = result["tool_calls"][0]["parameters"]["response"]
    assert {200: "Chào bạn", 401: "từ chối", 429: "giới hạn", 503: "sự cố"}[status] in reply
