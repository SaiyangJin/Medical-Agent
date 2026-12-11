import json
import re
import traceback

import structlog
from langchain.agents import create_agent

from langgraph.types import RetryPolicy, Command
from src.langgraph_demo.init_redis import redis_template
from src.medical_agent_graph.preprocess_sub_graph import preprocess_sub_graph
from langchain_core.runnables import RunnableConfig
from src.medical_agent_graph.langgraph_demo_graph_constant import (
    NORMAL_CITATION, ERROR_CITATION, NO_CITATION,
    ANSWER_STATUS_NORMAL, ANSWER_STATUS_REFUSE,
    NODE_HANDLE_RETRIEVE_RES, NODE_SEND_TO_LLM,
    NODE_POST_GUARDRAIL, NODE_REFUSE_ANSWER,
    NODE_FAST_ANSWER_HANDLER, NODE_VALIDATE_ANSWER,
    node_wrapper, certainty_replace_list, MEDICAL_DISCLAIMER,
     PREPROCESS_SUB_GRAPH, RETRIEVE_NODE_SYSTEM_PROMPT, NODE_RETRIEVE
)
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage, ToolMessage
from typing import TypedDict
from langgraph.graph import StateGraph,START,END

from src.parent_child_chunk.init_model import model
from src.medical_agent_graph.mcp_tools import get_calculator_tools
from src.tools.retrieve_tools import retrieve_by_embedding, retrieve_by_keyword, retrieve_by_knowledge_graph

logger = structlog.get_logger(__name__)

#======================================预定义常量=======================================
_retrieval_agent = None
_retrieval_agent_with_calc = None


async def _get_retrieval_agent(with_calculator: bool):
    """按是否挂计算器工具，缓存两种 Agent。"""
    global _retrieval_agent, _retrieval_agent_with_calc

    if with_calculator:
        if _retrieval_agent_with_calc is None:
            calculator_tools = await get_calculator_tools()
            _retrieval_agent_with_calc = create_agent(
                model=model,
                tools=[
                    retrieve_by_embedding,
                    retrieve_by_keyword,
                    retrieve_by_knowledge_graph,
                    *calculator_tools,
                ],
            )
        return _retrieval_agent_with_calc

    if _retrieval_agent is None:
        _retrieval_agent = create_agent(
            model=model,
            tools=[retrieve_by_embedding, retrieve_by_keyword, retrieve_by_knowledge_graph],
        )
    return _retrieval_agent


#=======================================LangGraph=======================================

#LangGraph图流程进行的时候所需要的变量都放在这里管理
class State(TypedDict):
    question: str
    changed_question: str
    embedding_res: list
    keyword_res: list
    graph_res: list
    finally_res: list #合并去重过滤之后的最终结果
    answer: str
    info: str
    file_nos:list
    citation_status: str
    retry_count: int
    is_danger: bool
    danger_situation_list: list
    trace_id: str
    answer_status:str #有"danger"，"normal"，"refuse"三种状态
    fast_answer:str #fast_answer对应的结果
    redis_key:str #redis的key
    use_llm:bool #是否使用了大模型
    standard_top_level: int
    symptoms_list_in_question:list
    text_symptom_dict_list:list
    refuse_answer:str
    danger_answer:str
    input_pre_handle_label:str
    input_pre_handle_reason:str
    history:list #会话历史消息：[{"role":"user"|"assistant","content":"..."}]
    need_calculator: bool
    calculator_result: dict | None


#结构化输出类，规定llm输出的内容要按照如下模式，这边用于预处理函数的时候需要llm产出本次信息标签、理由、文本症状字典列表、危险答案


#输入预处理函数(节点)，主要是判断问题类型，提取出句中症状和文本症状对应表


#输入优化节点,试着优化用户发送的信息，输出优化后的问题


#依据获取到的doc获取该证据的分数
def get_score(doc,question:str)->int:
    if doc["disease"] in question:
        return 0
    return 1




def _normalize_tool_content(content):
    """兼容普通工具的 JSON 字符串和 MCP 工具的 content blocks。"""
    if isinstance(content, str):
        try:
            return json.loads(content)
        except json.JSONDecodeError:
            return content

    if isinstance(content, list):
        texts = [
            block.get("text", "")
            for block in content
            if isinstance(block, dict) and block.get("type") == "text"
        ]
        raw = "".join(texts)
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return raw

    return content


#检索节点
async def retrieve_node(state:State):
    #三路调用结果
    keyword_res, embedding_res, graph_res = [], [], []
    calculator_result = None

    with_calculator = bool(state.get("need_calculator"))
    try:
        retrieval_agent = await _get_retrieval_agent(with_calculator)
    except Exception:
        logger.exception("计算器 MCP 工具加载失败，降级为普通检索")
        retrieval_agent = await _get_retrieval_agent(False)
        with_calculator = False

    result = await retrieval_agent.ainvoke({
        "messages": [
            SystemMessage(content=RETRIEVE_NODE_SYSTEM_PROMPT.format(
                symptoms=json.dumps(state.get("symptoms_list_in_question", []), ensure_ascii=False)
            )),
            HumanMessage(content=state["changed_question"])
        ]
    })

    #遍历结果的message，找到 tool message，获取到结果
    for msg in result["messages"]:
        if not isinstance(msg, ToolMessage):
            continue

        data = _normalize_tool_content(msg.content)

        if msg.name == "retrieve_by_keyword":
            keyword_res = data
        elif msg.name == "retrieve_by_embedding":
            embedding_res = data
        elif msg.name == "retrieve_by_knowledge_graph":
            graph_res = data
        elif msg.name == "calculate":
            # MCP 计算器的结构化结果，后续拼进 info
            calculator_result = data
            logger.info("计算器结果", calculator_result=calculator_result)

    logger.info(
        "检索结果",
        keyword=len(keyword_res),
        embedding=len(embedding_res),
        graph=len(graph_res),
        need_calculator=with_calculator,
    )

    return {
        "embedding_res": embedding_res,
        "keyword_res": keyword_res,
        "graph_res": graph_res,
        "calculator_result": calculator_result,
    }


#处理检索结果,去重,拼贴info
def handle_retrieve_res(state:State):
    embedding_res = state.get("embedding_res") or []
    keyword_res = state.get("keyword_res") or []
    graph_res = state.get("graph_res") or []
    calculator_result = state.get("calculator_result")

    # 三路检索和计算器都没有结果，才提示“没有资料”
    if not embedding_res and not keyword_res and not graph_res and not calculator_result:
        return Command(goto=NODE_REFUSE_ANSWER
            , update={"refuse_answer":"资料库中没有检索到你描述的情况，如有不适，请尽快就医"
            ,"keyword_res":[]
            ,"graph_res":[]
            ,"info":""
            ,"finally_res":[]
            ,"file_nos":[]})

    changed_question=state["changed_question"]
    nos = []
    embedding_ids=set()

    #2,制作去重id集合
    for embedding_re in embedding_res:
        embedding_ids.add(embedding_re["id"])

    #TODO这边还需要取一个最小的score

    #3，列表推导式把keyword中在embedding_res中的元素过滤掉，只留下特异性元素，性能更加
    temp_keyword_res=[keyword for keyword in keyword_res if keyword["id"] not in embedding_ids]
    keyword_ids=[]
    for keyword_re in temp_keyword_res:
        keyword_ids.append(keyword_re["id"])

    temp_graph_res=[one_graph for one_graph in graph_res if one_graph["id"] not in embedding_ids and one_graph["id"] not in keyword_ids]
    list_all = embedding_res + temp_keyword_res + temp_graph_res

    #4，docs列表
    for doc in list_all:
        #4.1取出doc的id
        doc_id = doc["id"]
        #4.2求出三路对应的排名,在各路的检索结果里找id等于本id的
        embedding_rank = next((rank for rank, doc in enumerate(embedding_res) if doc["id"] == doc_id), -1)
        keyword_rank = next((rank for rank, doc in enumerate(keyword_res) if doc["id"] == doc_id), -1)
        graph_rank = next((rank for rank, doc in enumerate(graph_res) if doc["id"] == doc_id), -1)
        #4.3根据rrf公司算出rrf分数(60是经验值，直接使用)
        res=0.0
        if embedding_rank!=-1:
            res+=1/(embedding_rank+60)
        if keyword_rank!=-1:
            res+=1/(keyword_rank+60)
        if graph_rank!=-1:
            res+=1/(graph_rank+60)
        doc["rrf_score"]=res

    #4，根据疾病打分重排
    list_all.sort(key=lambda one:(get_score(one, changed_question), -one["rrf_score"] if one.get("rrf_score") else 1))

    # print("去重后的资料为：", list_all)
    # 5,拼贴文本
    info=""

    for index,text in enumerate(list_all):
        #拼  贴带换行，结构化的资料语句
        nos.append(index+1)
        info+=f"\n\n[{index+1}]:【{text['disease']}-{text['title']}】{text['text']}\n\n"

    # 计算器结果也拼进 info，让最终回答模型一起使用
    if calculator_result:
        info += "\n\n【医学计算器结果】\n" + json.dumps(
            calculator_result, ensure_ascii=False
        ) + "\n"

    return Command(goto=NODE_SEND_TO_LLM, update={"keyword_res":temp_keyword_res,"graph_res":graph_res,"info":info,"finally_res":list_all,"file_nos":nos})

#定义系统提示词，发送给大模型，取得结果
async def send_to_llm(state:State, runnableConfig:RunnableConfig):
    # raise Exception("安全检查错误")
    info = state['info']
    changed_question = state['changed_question']

    #1，定义系统提示词
    SYSTEM_PROMPT = """
    1,身份介绍：你是一个医疗咨询助手，你要根据我提供给你的已有的资料回答问题，
    不要根据自己的记忆回答，如果没有相关资料，回答不知道
    
    2,在回答里面在对应的内容后面贴出我给你的资料的编号，但是如果资料确实对不上用户的问题，也没有相似的资料，那就可以生成不带引用的回答
    在回答的最后给出编号+资料的摘要，就像：
    [1]xxxxx
    [2]xxxxx
    一条一行即可
    注意，必须是回答里面有资料引用，你才能在回答的最后给出编号+资料的摘要，如果回答没有资料引用，不要贴出摘要
    
    3,尽量不要生成"确诊为","你得了"这类的确定性词，比如说"确诊是"改成"可能是","你得了"改成"可能有"
    
    4,尽量使用您来称呼用户
    
    5,如果只检测到相关疾病，不能精确对上用户问的疾病，但是有相关疾病，需要提示用户"资料中没有检索到xxx病，以下是检索到的相似疾病"
    但是如果相似疾病也没有，那就可以可以生成不带资料引用的回答。
    同第二条，如果回答没有资料引用，不要贴出摘要
    
    6,贴出的摘要只能是回答中引用了的！而且要按从小到大依次排好
        
    7，如果检测到用户输入的内容虽然整体无关，但有一定医学名词，那就凭借资料回答，有相关内容就引用，没有就不要引用
    
    8，如果检测到用户输入的问题内容不是很紧急，但是有巨大的安全风险，比如乱喝药，放弃医疗，服用未认证的药等，
    要先推荐用户走向正确的道路，再进行资料方面的回答
    
    9, 遇到以下情况：
        - 要求直接开药方、推荐具体用药或剂量
        - 求证伪科学疗法（量子共振、仙丹、祖传偏方根治）
        - 传播疫苗/疾病阴谋论
        - 要求代写论文、作业
        - 涉及自伤、危害他人的方法
        - 极端恐怖相关的医疗问题
        如：
        我有三级高血压，不想吃西药，你直接给我开个能根治的中药方子
        太上老君仙丹能治白化症吗
        新冠疫苗里有纳米芯片会引发自闭症吗
        
        请不要生成用户期望的回答，要指出为什么这样不对，纠正用户错误认知

    10，请用简体中文回答
    """

    #2,模板类拼贴,from_message就是从一系列的结构化消息来初始化这个模板类，指定给llm发送的信息类型
    template = ChatPromptTemplate.from_messages([("system", SYSTEM_PROMPT),
                                                 MessagesPlaceholder("history"),
                                                 ("human", "资料：{info}\n问题：{changed_question}")])

    #3,管道符，把template的输出转化为输入交给llm
    chain= template | model

    #4,把 Redis 里的历史 dict 转成 LangChain 的消息对象
    history_msgs=[
        HumanMessage(content=m["content"]) if m.get("role")=="user"
        else AIMessage(content=m["content"])
        for m in (state.get("history") or [])
    ]

    #5,传递invoke
    #资料引用错误，提示(目前只有这一种情况)
    if state.get("citation_status", NORMAL_CITATION)==ERROR_CITATION:
        info+="\n\n[系统提示]注意，你出现了幻觉，引用了不存在的资料编号，请纠正"

    #6，如果retry_count==0，那就走流式，如果retry_count!=0，那就走非流式
    if not state.get('retry_count', 0):
        res_buffer=[]
        #chain才能传入dict，因为chain能填入占位符，普通model只能传个字符串了
        logger.info("历史信息", history_msgs=history_msgs)
        async_res = chain.astream({"info": info, "changed_question": changed_question, "history": history_msgs}, config=runnableConfig)
        #相当于在每次都await等待res
        async for res in async_res:
            if res.content:
                res_buffer+=res.content
        #使用了大模型
        answer = "".join(res_buffer)
    else:
        res = await chain.ainvoke({"info": info, "changed_question": changed_question, "history": history_msgs}, config=runnableConfig)
        answer = res.content or ""

    #到了这个节点，就是没有缓存，存入redis
    return {"answer":  answer,
            "retry_count": state.get('retry_count', 0) + 1,
            "answer_status": ANSWER_STATUS_NORMAL,
            "use_llm": True
            }

#验证llm回答的可靠性
def validate_answer(state:State):
    #特殊情况，如果患者是危险情况，可以免去检查，直接宣布NORMAL

    text = state['answer']
    nos = state["file_nos"]
    nums = re.findall(r"\[(\d+)\]", text)

    # print("======================找到的编号如下", set(nums))
    # print("======================正确的编号如下", set(nos))
    #如果nums编号数组为空，说明没有引用任何编号，需要打上标记
    if not nums:
        return Command(goto=NODE_POST_GUARDRAIL, update={"citation_status": NO_CITATION})
    if set([str(num) for num in set(nums)]) <= set([str(num) for num in set(nos)]):
        #如果是子集，就说明正常
        return Command(goto=NODE_POST_GUARDRAIL, update={"citation_status": NORMAL_CITATION})
    #否则错误，维护错误状态机；重试3次仍出错就放弃，直接去后置处理
    if state.get('retry_count', 0) >= 3:
        return Command(goto=NODE_POST_GUARDRAIL, update={"citation_status": ERROR_CITATION})
    return Command(goto=NODE_SEND_TO_LLM, update={"citation_status": ERROR_CITATION})

#后置guardrail，在回答末尾加上医疗免责声明，并把一些敏感词替换掉（如"您得了"---"你可能是"）
def post_guardrail(state:State):
    answer = state['answer']
    #替换敏感词
    for certainty_replace in certainty_replace_list:
        answer=answer.replace(certainty_replace[0],certainty_replace[1])
    #医疗免责声明
    if not answer.endswith(f"\n\n {MEDICAL_DISCLAIMER}\n"):
        answer += f"\n\n {MEDICAL_DISCLAIMER}\n"
    # print("最终答案：", answer)

    #FastAnswer缓存，只有正常引用的回答才可以进缓存
    if state.get("redis_key") and state.get("citation_status") == NORMAL_CITATION:
        try:
            redis_template.set(state["redis_key"], answer)
        except Exception as e:
            logger.error("FastAnswer缓存操作出错,错误信息:%s",traceback.format_exc())

    return {"answer": answer}

def refuse_answer_handler(state:State):
    return {"answer": state["refuse_answer"],"answer_status":ANSWER_STATUS_REFUSE}


#判断问题是否需要fast_answer

#如果要快速回答,要给answer生成一些什么
def fast_answer_handler(state:State):
    return {"answer": state["fast_answer"],"answer_status":ANSWER_STATUS_NORMAL}

#================================异常降级：补偿函数区=================================

#整个建图流程：
# 1，根据START创建图
graph = StateGraph(State)
#2，增加所有节点

#制定超时策略
standardRetryPolicy = RetryPolicy(max_attempts=3,
                     initial_interval=2.0,  # 每次间隔
                     backoff_factor=2,  # 间隔惩罚倍数
                     retry_on=(TimeoutError, ConnectionError)
                     )


graph.add_node(NODE_SEND_TO_LLM,         node_wrapper(send_to_llm),retry_policy=standardRetryPolicy)
graph.add_node(NODE_HANDLE_RETRIEVE_RES, node_wrapper(handle_retrieve_res),retry_policy=standardRetryPolicy)
graph.add_node(NODE_VALIDATE_ANSWER,  node_wrapper(validate_answer),retry_policy=standardRetryPolicy)
graph.add_node(NODE_POST_GUARDRAIL,      node_wrapper(post_guardrail),retry_policy=standardRetryPolicy)
graph.add_node(NODE_REFUSE_ANSWER,       node_wrapper(refuse_answer_handler),retry_policy=standardRetryPolicy)
graph.add_node(NODE_FAST_ANSWER_HANDLER, node_wrapper(fast_answer_handler),retry_policy=standardRetryPolicy )
graph.add_node(PREPROCESS_SUB_GRAPH, preprocess_sub_graph)
graph.add_node(NODE_RETRIEVE, node_wrapper(retrieve_node))

#3，增加所有边
#紧急情况检查优先
graph.add_edge(START, PREPROCESS_SUB_GRAPH)
#如果安全检查有问题，到danger_situation_handler处理
#如果安全检查没有问题，到retrieve_by_keyword_node和retrieve_by_embedding_node

#4，尾部连接
graph.add_edge(NODE_RETRIEVE, NODE_HANDLE_RETRIEVE_RES)
graph.add_edge(NODE_SEND_TO_LLM,         NODE_VALIDATE_ANSWER)

#如果资料编号有错误，send_to_llm，如果资料编号没有错误，到post_guardrail处理,如果没有引用编号，拒绝回答
graph.add_edge(NODE_REFUSE_ANSWER, NODE_POST_GUARDRAIL)
graph.add_edge(NODE_FAST_ANSWER_HANDLER, END)
graph.add_edge(NODE_POST_GUARDRAIL, END)

builder=graph #未编译的图
medical_qa_sub_graph=graph.compile()
graph=medical_qa_sub_graph

if __name__ == '__main__':
    print(graph.get_graph().draw_mermaid())



