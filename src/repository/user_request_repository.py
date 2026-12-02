import time

from sqlalchemy.dialects.postgresql import insert

from src.parent_child_chunk.init_model import engine
from src.service.user_chat_table_init import user_chat_request_table


def save_user_request(thread_id, question, answer,session_id,cost_time,is_system_error):
    #你现在的写法是core写法，适合简单逻辑，后面orm的时候，再考虑引入实体
    with engine.begin() as conn:
        conn.execute(insert(user_chat_request_table), {
            "question": question,
            "trace_id": thread_id,  # 一次请求一个trace_id
            "thread_id": thread_id,
            "session_id": session_id,
            "answer": answer,
            "cost_time": cost_time,
            "is_system_error": is_system_error
        })
