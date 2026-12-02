from pydantic import BaseModel


class AskRequest(BaseModel):
    question: str
    thread_id: str  # 前端生成，一轮请求一个 thread_id（checkpointer 用）
    session_id: str = ""  # 前端生成，整个会话固定（Redis 历史用）


class RetryRequest(BaseModel):
    question: str
    thread_id: str  # 前端生成，一轮请求一个 thread_id（checkpointer 用）
    session_id: str = ""  # 前端生成，整个会话固定（Redis 历史用）


class AskResponse(BaseModel):
    code: int
    msg: str
    data: dict
