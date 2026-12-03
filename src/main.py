from contextlib import asynccontextmanager

import structlog
import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from psycopg_pool import AsyncConnectionPool

from src.data_graph.neo4j_init import neo4j_driver
from src.langgraph_demo.content_retrieve_graph import builder
from src.langgraph_demo.init_redis import redis_template
from src.logging_config import setup_logging
from src.parent_child_chunk.init_model import engine, get_pg_vector
from src.router.chat_router import router as chat_router
from src.router.test_router import router as test_router
from src.settings import settings

setup_logging()
logger = structlog.get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 启动自检：任一依赖不可用就立刻失败，避免服务带病启动
    try:
        get_pg_vector()                      # 触发 PGVector 连接 Postgres
        redis_template.ping()                # Redis 历史存取
        neo4j_driver.verify_connectivity()   # Neo4j 知识图谱检索
        logger.info("依赖服务自检通过")
    except Exception as exc:
        logger.exception("启动自检失败")
        raise RuntimeError("依赖服务不可用，应用启动失败") from exc

    # 构建 LangGraph 持久化环境，必须在生命周期进行，因为涉及到数据库连接池的创建，因为数据库连接池的创建涉及到异步操作，必须在应用启动时进行
    pool = AsyncConnectionPool(
        conninfo=settings.postgres_dsn,
        max_size=10,
        timeout=5,
        kwargs={"autocommit": True, "prepare_threshold": 0},
        open=False,
    )
    await pool.open()
    checkpointer = AsyncPostgresSaver(pool)
    await checkpointer.setup()
    app.state.graph = builder.compile(checkpointer=checkpointer)

    yield  # 启动完成，开始对外服务

    await pool.close()        # LangGraph checkpointer 的异步连接池
    engine.dispose()          # SQLAlchemy 同步连接池（PGVector + trace 写库）
    redis_template.close()    # Redis 连接池
    neo4j_driver.close()      # Neo4j 驱动
    logger.info("资源已释放")


app = FastAPI(lifespan=lifespan, title=settings.app_name)
app.include_router(chat_router)
app.include_router(test_router)


# 全局异常处理器，（py处理器这么落寞了吗）
@app.exception_handler(Exception)
async def all_exception_handler(request: Request, exc: Exception):
    logger.exception("未处理异常")
    return JSONResponse(status_code=200, content={"code": 500, "msg": "系统异常", "data": {}})


def run() -> None:
    uvicorn.run(
        app,
        host=settings.app_host,
        port=settings.app_port,
        loop="asyncio:SelectorEventLoop",
        log_config=None,
    )


if __name__ == '__main__':
    run()
