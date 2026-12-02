from sqlalchemy.dialects.postgresql import insert

from src.parent_child_chunk.init_model import engine
from src.langgraph_demo.trace_table_init import trace_table


def save_traces(trace_list: list[dict]) -> None:
    """批量写入本轮请求的 trace。调用方负责在写完后 clear 列表。"""
    if not trace_list:
        return
    with engine.begin() as conn:
        conn.execute(insert(trace_table), trace_list)
