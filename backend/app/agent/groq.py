from typing import Literal

import httpx
from pydantic import BaseModel, Field

from ..config import settings


class ToolCall(BaseModel):
    tool: Literal["InforTool", "WorkspaceTool", "ActionTool"]
    parameters: dict


class ToolPlan(BaseModel):
    calls: list[ToolCall] = Field(min_length=1, max_length=15)


async def call_groq_api(query: str, system_prompt: str) -> str:
    # Credentials stay outside the conversation, LangGraph state and tool arguments.
    key = settings.GROQ_API_KEY.get_secret_value().strip()
    async with httpx.AsyncClient(timeout=httpx.Timeout(35, connect=8)) as client:
        response = await client.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": f"Bearer {key}"},
            json={
                "model": settings.GROQ_MODEL,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": query},
                ],
                "response_format": {"type": "json_object"},
                "reasoning_effort": "low",
                "include_reasoning": False,
                "temperature": 0.1,
                "max_completion_tokens": 2048,
            },
        )
    response.raise_for_status()
    choice = response.json()["choices"][0]
    if choice["finish_reason"] != "stop":
        raise ValueError("Incomplete response")
    return choice["message"]["content"]


def groq_error_message(exc: Exception) -> str:
    if isinstance(exc, httpx.HTTPStatusError):
        status = exc.response.status_code
        if status in (401, 403):
            return "Groq từ chối truy cập. Quản trị viên cần kiểm tra khóa API và quyền dùng mô hình."
        if status == 402:
            return "Tài khoản Groq của máy chủ cần kiểm tra hạn mức thanh toán."
        if status == 429:
            return "Groq đang giới hạn số yêu cầu. Hãy thử lại sau hoặc dùng lệnh nhanh."
        if status >= 500:
            return "Groq đang gặp sự cố. Vui lòng thử lại sau."
    if isinstance(exc, httpx.RequestError):
        return "Không thể kết nối đến Groq. Vui lòng thử lại sau."
    return "Mình chưa xử lý được phản hồi từ Groq. Hãy thử diễn đạt lại hoặc dùng lệnh nhanh."
