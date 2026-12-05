"""输入预处理子图：缓存判断 → 意图/症状提取 → 问题改写。

注意：危险、拒答、缓存命中这三个出口要跳到父图节点，因此使用
Command(graph=Command.PARENT, goto=...)。
"""

import traceback
from typing import Literal, TypedDict, cast

import pypinyin
import structlog
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command
from pydantic import BaseModel

from src.langgraph_demo.init_redis import redis_template
from src.langgraph_demo.langgraph_demo_graph_constant import (
    NODE_DANGER_HANDLER,
    NODE_FAST_ANSWER_HANDLER,
    NODE_FAST_ANSWER_JUDGER,
    NODE_INPUT_GREATER,
    NODE_INPUT_PRE_HANDLE,
    NODE_REFUSE_ANSWER,
    NODE_REWRITE_WITH_HISTORY,
    RETRIEVE_SUB_GRAPH,
    ANSWER_STATUS_DANGER,
    ANSWER_STATUS_REFUSE,
    alias_transport_white_list,
    common_disease_dict,
    disease_list,
    node_wrapper,
    whole_symptoms_list,
)
from src.parent_child_chunk.content_retrieve_constant import ABSTRACT_SYMPTOM_PROMPT
from src.parent_child_chunk.init_model import model

logger = structlog.get_logger(__name__)


class State(TypedDict):
    question: str
    trace_id: str
    history: list
    changed_question: str
    symptoms_list_in_question: list
    text_symptom_dict_list: list
    input_pre_handle_label: str
    answer_status: str
    danger_answer: str
    is_danger: bool
    refuse_answer: str
    redis_key: str
    fast_answer: str


class OutputStructure(BaseModel):
    label: Literal["danger", "irrelevant", "normal"]
    reason: str
    text_symptom_dict_list: list
    danger_answer: str


def input_pre_handle(state: State):
    symptoms_list_in_question = []

    if whole_symptoms_list:
        SYSTEM_PROMPT = (
            ABSTRACT_SYMPTOM_PROMPT
            + "\n以下是症状列表:\n"
            + ",".join(whole_symptoms_list)
            + "\n\n以下是用户问题\n"
            + state["question"]
        )
        structured_model = model.with_structured_output(OutputStructure)
        res = cast(OutputStructure, structured_model.invoke(SYSTEM_PROMPT))
        logger.info("res", res=res)

        label = res.label
        reason = res.reason
        logger.info("本条评判", label=label, reason=reason)
        danger_answer = res.danger_answer
        text_symptom_dict_list = res.text_symptom_dict_list

        if text_symptom_dict_list:
            symptoms_list_in_question = list(
                set(one_dict["symptom"] for one_dict in text_symptom_dict_list)
            )

        if label == "normal":
            return Command(
                goto=NODE_INPUT_GREATER,
                update={
                    "symptoms_list_in_question": symptoms_list_in_question,
                    "text_symptom_dict_list": text_symptom_dict_list,
                    "input_pre_handle_label": label,
                },
            )

        if label == "danger":
            # 危险出口：跳到父图的危险处理节点
            return Command(
                graph=Command.PARENT,
                goto=NODE_DANGER_HANDLER,
                update={
                    "input_pre_handle_label": label,
                    "answer_status": ANSWER_STATUS_DANGER,
                    "danger_answer": danger_answer,
                    "is_danger": True,
                },
            )

        if label == "irrelevant":
            # 拒答出口：跳到父图的拒答节点
            return Command(
                graph=Command.PARENT,
                goto=NODE_REFUSE_ANSWER,
                update={
                    "input_pre_handle_label": label,
                    "answer_status": ANSWER_STATUS_REFUSE,
                    "refuse_answer": "本问题超出了我的能力范围",
                },
            )

    return Command(
        goto=NODE_INPUT_GREATER,
        update={
            "symptoms_list_in_question": [],
            "text_symptom_dict_list": [],
            "input_pre_handle_label": "normal",
        },
    )


def _normal_update(state: State, changed_question: str):
    """正常路径更新：把预处理算出的字段交给子图里的 rewrite 节点。"""
    return {
        "changed_question": changed_question,
        "symptoms_list_in_question": state.get("symptoms_list_in_question") or [],
        "text_symptom_dict_list": state.get("text_symptom_dict_list") or [],
        "input_pre_handle_label": state.get("input_pre_handle_label") or "",
    }


def _to_retrieve(state: State, changed_question: str):
    """rewrite 正常结束：跳回父图检索子图。"""
    update = _normal_update(state, changed_question)
    return Command(
        graph=Command.PARENT,
        goto=RETRIEVE_SUB_GRAPH,
        update=update,
    )


def input_greater(state: State):
    question = state["question"]

    for alias in alias_transport_white_list:
        if alias in question:
            return _normal_update(state, question)

    if len(question) < 2:
        return _normal_update(state, question)

    lens = max([len(key) for key in common_disease_dict.keys()])
    standard_top_level = lens

    pinyin_disease_replace_list = []
    alias_disease_replace_list = []

    pinyin_disease_map = {}
    for disease in disease_list:
        pinyin_disease_map["".join(pypinyin.lazy_pinyin(disease))] = disease

    changed_question = question
    top_level = standard_top_level if len(question) > standard_top_level else len(question)

    for i in range(top_level + 1, 0, -1):
        for j in range(0, len(question) - i):
            window_start = j
            window_end = i + j
            word = question[window_start:window_end + 1]
            word_pinyin = "".join(pypinyin.lazy_pinyin(word))

            if word_pinyin in pinyin_disease_map.keys() and word not in disease_list:
                pinyin_disease_replace_list.append(
                    (window_start, window_end, pinyin_disease_map[word_pinyin])
                )

            if word in common_disease_dict.keys() and word not in disease_list:
                alias_disease_replace_list.append((word, common_disease_dict[word]))

    for start, end, disease_name in pinyin_disease_replace_list:
        changed_question = (
            changed_question[:start] + disease_name + changed_question[end + 1:]
        )
    for old_word, new_word in alias_disease_replace_list:
        changed_question = changed_question.replace(old_word, new_word)

    text_symptom_dict_list = state["text_symptom_dict_list"]
    if text_symptom_dict_list:
        for text_symptom_dict in text_symptom_dict_list:
            if text_symptom_dict["text"]:
                changed_question = changed_question.replace(
                    text_symptom_dict["text"], text_symptom_dict["symptom"]
                )

    return _normal_update(state, changed_question)


REWRITE_PROMPT = """
你的任务是指代消解：根据对话历史，把用户当前的问题改写成一句不依赖上下文、可以独立理解的话。

要求：
1. 从历史中找到用户问题里指代词（那、它、这个、这种、上面说的、刚才提到的等）实际指代的东西，替换进去
2. 改写后语义要通顺
3. 如果用户原本的表述不通顺，在不改变原意的前提下适度改善
4. 如果当前问题本身已经完整、不依赖上下文，原样返回
5. 只输出改写后的这一句话，不要解释、不要加引号
"""


def rewrite_with_history(state: State):
    """指代消解：用最近 2 轮对话把追问改写成独立问题，然后跳回父图检索。"""
    history = state.get("history") or []
    question = state.get("changed_question") or state["question"]

    if not history:
        return _to_retrieve(state, question)

    hist_text = "\n".join(
        f"{'用户' if m.get('role') == 'user' else '助手'}：{(m.get('content') or '')[:200]}"
        for m in history[-4:]
    )
    try:
        res = model.invoke(
            f"{REWRITE_PROMPT}\n\n对话历史：\n{hist_text}\n\n用户当前问题：{question}"
        )
        standalone = (res.content or "").strip().strip("「」\"'")
        return _to_retrieve(state, standalone or question)
    except Exception:
        return _to_retrieve(state, question)


def abstract_question_keyword(question: str):
    question = question.strip().rstrip("? . ! ！？")
    if question.endswith(
        ("是什么", "是啥", "是怎么回事", "是什么情况", "是什么病", "啥病", "是怎么个事")
    ):
        return "定义"
    if question.startswith(("介绍一下", "讲讲", "介绍", "给我详细介绍")):
        return "定义"
    return None


def abstract_disease_keyword(question: str):
    question = question.strip().rstrip("? . ! ！？")
    res = []
    for disease in disease_list:
        if disease in question:
            res.append(disease)
    return None if len(res) != 1 else res[0]


def fast_answer_judger(state: State):
    disease = abstract_disease_keyword(state["question"])
    question_type = abstract_question_keyword(state["question"])

    if not disease or not question_type:
        return Command(goto=NODE_INPUT_PRE_HANDLE)

    redis_key = f"fast:{disease}:{question_type}"
    cached = redis_template.get(redis_key)

    if not cached:
        return Command(goto=NODE_INPUT_PRE_HANDLE, update={"redis_key": redis_key})

    # 缓存命中出口：跳到父图的快速回答节点
    return Command(
        graph=Command.PARENT,
        goto=NODE_FAST_ANSWER_HANDLER,
        update={"fast_answer": cached, "redis_key": redis_key},
    )


def input_pre_handle_fall_back(state: State):
    logger.error("输入预处理函数出错,错误信息:%s", traceback.format_exc())
    return Command(
        goto=NODE_INPUT_GREATER,
        update={
            "symptoms_list_in_question": [],
            "text_symptom_dict_list": [],
            "input_pre_handle_label": "normal",
        },
    )


def input_greater_fall_back(state: State):
    logger.error("输入优化节点出错,错误信息:%s", traceback.format_exc())
    return _normal_update(state, state["question"])


def fast_answer_fall_back(state: State):
    logger.error("快速回答节点出错,错误信息:%s", traceback.format_exc())
    return Command(goto=NODE_INPUT_PRE_HANDLE, update={"fast_answer": None, "redis_key": None})


preprocess_builder = StateGraph(State)
preprocess_builder.add_node(
    NODE_FAST_ANSWER_JUDGER, node_wrapper(fast_answer_judger, fast_answer_fall_back)
)
preprocess_builder.add_node(
    NODE_INPUT_PRE_HANDLE, node_wrapper(input_pre_handle, input_pre_handle_fall_back)
)
preprocess_builder.add_node(
    NODE_INPUT_GREATER, node_wrapper(input_greater, input_greater_fall_back)
)
preprocess_builder.add_node(
    NODE_REWRITE_WITH_HISTORY, node_wrapper(rewrite_with_history)
)

preprocess_builder.add_edge(START, NODE_FAST_ANSWER_JUDGER)
preprocess_builder.add_edge(NODE_INPUT_GREATER, NODE_REWRITE_WITH_HISTORY)

# 所有出口（缓存命中、危险、拒答、正常）都由 Command.PARENT 跳回父图，
# 因此子图不需要 END，父图也不要给 preprocess 连静态出边。
preprocess_sub_graph = preprocess_builder.compile()
