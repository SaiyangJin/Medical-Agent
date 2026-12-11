import time
from collections.abc import AsyncIterator
from typing import Any

import structlog

from src.langgraph_demo.history_store import append_turn, load_history
from src.medical_agent_graph.langgraph_demo_graph_constant import (
    NODE_SEND_TO_LLM,
    trace_list,
)
from src.repository.trace_repository import save_traces
from src.repository.user_request_repository import save_user_request
from src.schema.chat import AskRequest, RetryRequest
from src.settings import settings

logger = structlog.get_logger(__name__)


async def stream_chat(graph: Any, ask_request: AskRequest) -> AsyncIterator[dict]:
    """正常对话：监听 langgraph 事件并流式返回，同时记录 trace 和执行记录。"""
    question = ask_request.question
    thread_id = ask_request.thread_id
    session_id = ask_request.session_id
    user_id = ask_request.user_id or settings.user_id
    config = {"configurable": {"thread_id": thread_id}}

    # 从 Redis 取出本会话的历史，随输入一起塞进图的 State
    history = load_history(user_id, session_id)

    start_time = time.time()
    answer = ""
    final_answer = ""
    try:
        async for ev in graph.astream_events(
                input={"question": question, "trace_id": thread_id, "history": history},
                version="v2",
                config=config,
                subgraphs=True):
            if ev["event"] == "on_chat_model_stream":
                # 只转发最终回答节点；检索 Agent / 工具调用的 token 不推给前端
                node_name = ev.get("metadata", {}).get("langgraph_node")
                if node_name != NODE_SEND_TO_LLM:
                    continue
                if ev["data"]["chunk"].content:
                    chunk = ev["data"]["chunk"].content
                    answer += chunk
                    yield {"data": chunk}
            elif ev["event"] == "on_chain_end":
                if "data" in ev:
                    if "output" in ev["data"]:
                        if isinstance(ev["data"]["output"], dict) and "answer" in ev["data"]["output"]:
                            final_answer = ev["data"]["output"]["answer"]
        logger.info("final_answer", final_answer=final_answer)
        if final_answer:
            answer = final_answer
            # 本轮正常结束才写入 Redis 会话历史
            append_turn(user_id, session_id, question, final_answer)
            yield {"data": final_answer, "event": "done"}
    except Exception:
        save_user_request(
            thread_id=thread_id,
            question=question,
            answer=answer,
            session_id=session_id,
            cost_time=time.time() - start_time,
            is_system_error=True,
        )
        raise
    finally:
        save_traces(trace_list)
        trace_list.clear()
    # 只有正常走完才会执行到这里；异常在 except 里已记录并 re-raise
    save_user_request(
        thread_id=thread_id,
        question=question,
        answer=answer,
        session_id=session_id,
        cost_time=time.time() - start_time,
        is_system_error=False,
    )


async def stream_retry(graph: Any, retry_request: RetryRequest) -> AsyncIterator[dict]:
    """中断续跑：同一个 thread_id，输入传 None，从最后一个 checkpoint 继续。"""
    question = retry_request.question
    thread_id = retry_request.thread_id
    session_id = retry_request.session_id
    user_id = retry_request.user_id or settings.user_id
    config = {"configurable": {"thread_id": thread_id}}

    start_time = time.time()
    answer = ""
    final_answer = ""
    try:
        async for ev in graph.astream_events(
                None, version="v2", config=config, subgraphs=True):
            if ev["event"] == "on_chat_model_stream":
                node_name = ev.get("metadata", {}).get("langgraph_node")
                if node_name != NODE_SEND_TO_LLM:
                    continue
                if ev["data"]["chunk"].content:
                    chunk = ev["data"]["chunk"].content
                    answer += chunk
                    yield {"data": chunk}
            elif ev["event"] == "on_chain_end":
                if "data" in ev:
                    if "output" in ev["data"]:
                        if isinstance(ev["data"]["output"], dict) and "answer" in ev["data"]["output"]:
                            final_answer = ev["data"]["output"]["answer"]
        logger.info("final_answer", final_answer=final_answer)

        if not final_answer:
            # 中断重试可能没有事件发出，需要直接检查一次 state
            state = await graph.aget_state(config)
            final_answer = state.values.get("answer", "")
        if final_answer:
            answer = final_answer
            append_turn(user_id, session_id, question, final_answer)
            yield {"data": final_answer, "event": "done"}
    except Exception:
        save_user_request(
            thread_id=thread_id,
            question=question,
            answer=answer,
            session_id=session_id,
            cost_time=time.time() - start_time,
            is_system_error=True,
        )
        raise
    finally:
        save_traces(trace_list)
        trace_list.clear()
    save_user_request(
        thread_id=thread_id,
        question=question,
        answer=answer,
        session_id=session_id,
        cost_time=time.time() - start_time,
        is_system_error=False,
    )
