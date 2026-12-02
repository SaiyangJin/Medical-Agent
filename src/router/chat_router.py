from fastapi import APIRouter, Request
from sse_starlette import EventSourceResponse

from src.schema.chat import AskRequest, RetryRequest
from src.service import chat_service

router = APIRouter(tags=["chat"])


@router.post("/chat")
def chat(body: AskRequest, http_request: Request):
    """正常对话：SSE 流式返回。"""
    return EventSourceResponse(
        chat_service.stream_chat(http_request.app.state.graph, body)
    )


@router.post("/retry")
def retry(body: RetryRequest, http_request: Request):
    """从中断处续跑：同一个 thread_id，输入为 None。"""
    return EventSourceResponse(
        chat_service.stream_retry(http_request.app.state.graph, body)
    )
