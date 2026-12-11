"""顶层主图：安全/意图路由 + 闲聊 + 危险处理 + 医学问答子图。"""

import structlog
from langchain.agents import create_agent
from langchain_core.messages import HumanMessage
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command
from pydantic import BaseModel
from typing import Literal

from src.medical_agent_graph.langgraph_demo_graph_constant import (
    ANSWER_STATUS_DANGER,
    ANSWER_STATUS_NORMAL,
    MEDICAL_QA_SUB_GRAPH,
    NODE_CHITCHAT,
    NODE_DANGER_HANDLER,
    NODE_INTENT_ROUTER,
    NODE_SAFETY_CHECK,
    danger_word_list,
    node_wrapper,
)
from src.medical_agent_graph.mcp_tools import get_calculator_tools
from src.medical_agent_graph.medical_qa_sub_graph import (
    State as MedicalQAState,
    medical_qa_sub_graph,
)
from src.parent_child_chunk.init_model import model

logger = structlog.get_logger(__name__)


class State(MedicalQAState):
    primary: str
    intent_reason: str


class IntentDecision(BaseModel):
    primary: Literal["danger", "medical_qa", "chitchat"]
    need_calculator: bool = False
    reason: str = ""


INTENT_PROMPT = """你是医疗助手的前置意图路由器。根据用户问题判断 primary 意图。

可选 primary：
1. danger：出现急症、危及生命、自伤/伤人、严重出血、呼吸困难、意识障碍等，优先级最高。
2. medical_qa：需要医学资料、疾病知识、症状、用药、检查、治疗等信息才能回答的问题。
3. chitchat：寒暄、自我介绍、询问助手能力、非医学闲聊、与医学无关的问题。

need_calculator：
- 只有当用户明确要求进行医学计算（BMI、BSA、eGFR、各种评分等）时为 true；
- 普通医学问答为 false；
- 如果用户只要求计算、不需要解释医学知识，primary=chitchat 且 need_calculator=true（闲聊节点会用计算器 Agent 处理）；
- 如果既需要医学知识/解释又需要计算，primary=medical_qa 且 need_calculator=true。

判断原则：
- danger 永远优先；
- 拿不准时 primary=medical_qa，不要猜 chitchat 或 danger；
- 不要因为问题里出现数字就判定为计算器。

用户问题：
{question}

最近对话历史：
{history}
"""

DANGER_PROMPT = """用户可能描述了需要紧急处理的情况：
{question}

请用简体中文简短、明确地提醒用户：
1. 这可能属于需要急诊评估的情况；
2. 立即前往医院急诊或拨打 120；
3. 不要自行用药、不要等待观察；
4. 不要给出具体诊断。
语气要冷静、直接，不要制造恐慌。"""

CHITCHAT_PROMPT = """你是医疗咨询助手。请用简体中文简短回应用户的寒暄或非医学问题，并自然引导用户：
- 描述症状或想了解的健康问题；
- 或使用医学计算器（如 BMI、BSA、eGFR）。

不要提供具体医疗诊断，不要编造医学资料。

用户：{question}
"""

CALCULATOR_CHITCHAT_PROMPT = """你是医疗助手，可以调用医学计算器 MCP 工具。
- 如果用户同时寒暄，先简短回应一句；
- 如果用户要求计算，先确认参数是否齐全，再调用 list_calculators / get_calculator_info / calculate；
- 参数不全时向用户追问；
- 计算完成后给出数值、分类和简短解释；
- 不要提供诊断，提醒结果仅供参考。"""

intent_model = model.with_structured_output(IntentDecision)
_chitchat_calculator_agent = None


def safety_check(state: State):
    """规则级安全检查，优先于 LLM 意图判断。"""
    question = state["question"]
    for word in danger_word_list:
        if word in question:
            logger.warning("命中危险词", word=word)
            return Command(
                goto=NODE_DANGER_HANDLER,
                update={"primary": "danger", "intent_reason": f"危险词: {word}"},
            )
    return Command(goto=NODE_INTENT_ROUTER)


def intent_router(state: State):
    history = state.get("history") or []
    history_text = "\n".join(
        f"{'用户' if m.get('role') == 'user' else '助手'}：{(m.get('content') or '')[:200]}"
        for m in history[-4:]
    )
    prompt = INTENT_PROMPT.format(question=state["question"], history=history_text or "无")

    try:
        decision = intent_model.invoke(prompt)
    except Exception:
        logger.exception("意图识别失败，降级为医学问答")
        decision = IntentDecision(primary="medical_qa", reason="fallback")

    logger.info(
        "意图识别",
        primary=decision.primary,
        need_calculator=decision.need_calculator,
        reason=decision.reason,
    )

    if decision.primary == "danger":
        return Command(
            goto=NODE_DANGER_HANDLER,
            update={"primary": "danger", "intent_reason": decision.reason},
        )

    if decision.primary == "medical_qa":
        return Command(
            goto=MEDICAL_QA_SUB_GRAPH,
            update={
                "primary": "medical_qa",
                "need_calculator": decision.need_calculator,
                "intent_reason": decision.reason,
            },
        )

    return Command(
        goto=NODE_CHITCHAT,
        update={
            "primary": "chitchat",
            "need_calculator": decision.need_calculator,
            "intent_reason": decision.reason,
        },
    )


def danger_node(state: State):
    answer = state.get("danger_answer")
    if not answer:
        response = model.invoke(DANGER_PROMPT.format(question=state["question"]))
        answer = response.content or "请立即前往医院急诊或拨打 120。"
    return {"answer": answer, "answer_status": ANSWER_STATUS_DANGER}


async def chitchat_node(state: State):
    question = state["question"]

    if state.get("need_calculator"):
        try:
            tools = await get_calculator_tools()
            global _chitchat_calculator_agent
            if _chitchat_calculator_agent is None:
                _chitchat_calculator_agent = create_agent(
                    model=model,
                    tools=tools,
                    system_prompt=CALCULATOR_CHITCHAT_PROMPT,
                )
            result = await _chitchat_calculator_agent.ainvoke({
                "messages": [HumanMessage(content=question)]
            })
            answer = result["messages"][-1].content or "计算器暂时没有返回结果。"
            return {"answer": answer, "answer_status": ANSWER_STATUS_NORMAL}
        except Exception:
            logger.exception("计算器 MCP 不可用，降级为普通闲聊")
            question = question + "\n\n（计算器暂时不可用，请稍后再试。）"

    response = model.invoke(CHITCHAT_PROMPT.format(question=question))
    return {"answer": response.content or "", "answer_status": ANSWER_STATUS_NORMAL}


graph = StateGraph(State)
graph.add_node(NODE_SAFETY_CHECK, node_wrapper(safety_check))
graph.add_node(NODE_INTENT_ROUTER, node_wrapper(intent_router))
graph.add_node(NODE_DANGER_HANDLER, node_wrapper(danger_node))
graph.add_node(NODE_CHITCHAT, node_wrapper(chitchat_node))
graph.add_node(MEDICAL_QA_SUB_GRAPH, medical_qa_sub_graph)

graph.add_edge(START, NODE_SAFETY_CHECK)
graph.add_edge(NODE_DANGER_HANDLER, END)
graph.add_edge(NODE_CHITCHAT, END)
graph.add_edge(MEDICAL_QA_SUB_GRAPH, END)

builder = graph
graph = graph.compile()
