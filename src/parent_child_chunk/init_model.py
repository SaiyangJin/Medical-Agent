#导入环境变量包
import asyncio

from langchain.agents import create_agent
#引入向量数据库操作包
from langchain_postgres import PGVector
#导入向量模型类
from langchain_openai import OpenAIEmbeddings, ChatOpenAI
from openai import OpenAI
#导入sql操作类
from sqlalchemy import (create_engine)

from src.settings import settings

#链接引擎
DATA_BASE_URL = settings.database_url
engine = create_engine(DATA_BASE_URL, connect_args={"connect_timeout": 5})


#创建向量化模型
embeddingModel = OpenAIEmbeddings(base_url=settings.llm_base_url,
                                  model=settings.embedding_model,
                                  api_key=settings.dashscope_api_key
                                  ,check_embedding_ctx_length=False
                                  ,chunk_size=10#单次请求最多20次
                                  ,timeout=300)
#制造向量数据库操作对象
#PGVector 在构造时就会连数据库，所以做成懒加载，由 lifespan 启动时主动触发
_pg_vector: PGVector | None = None

#在需要的时候才去创建向量数据库操作对象
def get_pg_vector() -> PGVector:
    global _pg_vector
    if _pg_vector is None:
        _pg_vector = PGVector(embeddingModel,
                              connection=engine,
                              collection_name="disease_child_chuck",
                              use_jsonb=True,
                              # pre_delete_collection=True #插入之前先删表的元素（开发阶段）
                              )
    return _pg_vector
#创建大语言模型
model = ChatOpenAI(base_url=settings.llm_base_url,
                   model=settings.llm_model, api_key=settings.dashscope_api_key, timeout=settings.llm_timeout)


# backupModel = ChatOpenAI(base_url="https://ws-8v7hg43jappdrllz.cn-beijing.maas.aliyuncs.com/compatible-mode/v1",
#                          model="qwen3.8-27b", api_key=os.environ.get("DASHSCOPE_API_KEY"), timeout=300000)


#快速
# model = ChatOpenAI(base_url="https://ark.cn-beijing.volces.com/api/v3",
#                    model="doubao-seed-2-0-mini-260428", api_key=os.environ.get("BYTE_DANCE_API_KEY"), timeout=300000)

#推理
# model = ChatOpenAI(base_url="https://ark.cn-beijing.volces.com/api/v3",
#                    model="deepseek-v4-pro-ga-260813", api_key=os.environ.get("BYTE_DANCE_API_KEY"), timeout=300000)


async def stream():
    async for chuck in model.astream("菊池病是什么"):
        print(chuck.content,end="")
if __name__ == '__main__':
    asyncio.run(stream())
