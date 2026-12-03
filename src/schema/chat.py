from pydantic import BaseModel


class AskRequest(BaseModel):
    question: str
    thread_id: str  # 前端生成，一轮请求一个 thread_id（checkpointer 用）
    session_id: str = ""  # 前端生成，整个会话固定（Redis 历史用）
    user_id: str = ""  # Java BFF 注入，用于按用户隔离 Redis 历史


class RetryRequest(BaseModel):
    question: str
    thread_id: str  # 前端生成，一轮请求一个 thread_id（checkpointer 用）
    session_id: str = ""  # 前端生成，整个会话固定（Redis 历史用）
    user_id: str = ""  # Java BFF 注入，用于按用户隔离 Redis 历史


class AskResponse(BaseModel):
    code: int
    msg: str
    data: dict
