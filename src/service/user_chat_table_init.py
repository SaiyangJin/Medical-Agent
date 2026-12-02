import datetime

from sqlalchemy import (Table, MetaData, Column, Text, JSON, Boolean, DateTime,
                        TIMESTAMP, BigInteger, DOUBLE, Float, func)
from sqlalchemy.dialects.postgresql import JSONB

from src.parent_child_chunk.init_model import engine
meta_data = MetaData()
user_chat_request_table = Table("user_chat_request", meta_data,
                                Column("id", BigInteger, primary_key=True),
                                Column("question", Text, nullable=False),
                                Column("answer", Text, nullable=False),
                                Column("trace_id", Text, nullable=False),
                                Column("thread_id", Text, nullable=True),
                                Column("session_id", Text, nullable=True),
                                Column("cost_time", Float, nullable=False),
                                Column("is_system_error", Boolean, nullable=False),
                                # func.now()保证在插入的时候能获取当前时间，server_default就是到服务器端插入的时候才获取当前时间
                                Column("create_time", DateTime, nullable=False,server_default=func.now()))
if __name__ == '__main__':

    #创建表
    meta_data.drop_all(engine)
    meta_data.create_all(engine)