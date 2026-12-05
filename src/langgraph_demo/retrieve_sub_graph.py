#LangGraph图流程进行的时候所需要的变量都放在这里管理
import traceback
from typing import TypedDict
import structlog
from langgraph.constants import START, END
from langgraph.graph import StateGraph
from src.langgraph_demo.langgraph_demo_graph_constant import NODE_RETRIEVE_KEYWORD, NODE_RETRIEVE_EMBEDDING, \
    NODE_RETRIEVE_GRAPH, node_wrapper
from src.parent_child_chunk.content_retrieve import retrieve_by_keyword, retrieve_by_embedding, \
    retrieve_by_knowledge_graph


class State(TypedDict):
    question: str
    trace_id: str

    changed_question: str
    embedding_res: list
    keyword_res: list
    graph_res: list
    embedding_retrieval_status:bool
    keyword_retrieval_status:bool
    graph_retrieval_status:bool
    symptoms_list_in_question:list

logger = structlog.get_logger(__name__)

# 第一条链路:关键词检索
def retrieve_by_keyword_node(state:State):
    return {"keyword_res":retrieve_by_keyword(state['changed_question']),"keyword_retrieval_status":True}

# 第二条链路:向量检索
def retrieve_by_embedding_node(state:State):
    return {"embedding_res":retrieve_by_embedding(state['changed_question'],10),"embedding_retrieval_status":True}

# 第三条链路:知识图谱检索
def retrieve_by_knowledge_graph_node(state:State):
    return {"graph_res": retrieve_by_knowledge_graph(state["changed_question"],state.get("symptoms_list_in_question",None)),"graph_retrieval_status":True}

def embedding_fall_back(state:State):
    logger.error("向量检索节点出错,错误信息:%s",traceback.format_exc())
    return {"embedding_retrieval_status":False,"embedding_res":[]}

def keyword_fall_back(state:State):
    logger.error("关键词检索节点出错,错误信息:%s",traceback.format_exc())
    return {"keyword_retrieval_status":False,"keyword_res":[]}

def graph_fall_back(state:State):
    logger.error("知识图谱检索节点出错,错误信息:%s",traceback.format_exc())
    return {"graph_retrieval_status":False,"graph_res":[]}


#定义图
retrieve_sub_graph_builder = StateGraph(State)
retrieve_sub_graph_builder.add_node(NODE_RETRIEVE_KEYWORD,    node_wrapper(retrieve_by_keyword_node,keyword_fall_back))
retrieve_sub_graph_builder.add_node(NODE_RETRIEVE_EMBEDDING,  node_wrapper(retrieve_by_embedding_node,embedding_fall_back))
retrieve_sub_graph_builder.add_node(NODE_RETRIEVE_GRAPH,      node_wrapper(retrieve_by_knowledge_graph_node,graph_fall_back))

retrieve_sub_graph_builder.add_edge(START,NODE_RETRIEVE_KEYWORD)
retrieve_sub_graph_builder.add_edge(START,NODE_RETRIEVE_EMBEDDING)
retrieve_sub_graph_builder.add_edge(START,NODE_RETRIEVE_GRAPH)

retrieve_sub_graph_builder.add_edge(NODE_RETRIEVE_KEYWORD,END)
retrieve_sub_graph_builder.add_edge(NODE_RETRIEVE_EMBEDDING,END)
retrieve_sub_graph_builder.add_edge(NODE_RETRIEVE_GRAPH,END)

retrieve_sub_graph = retrieve_sub_graph_builder.compile()
