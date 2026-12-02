from collections.abc import Iterable

from sqlalchemy import MetaData, Table, select

from src.parent_child_chunk.init_model import engine
from src.parent_child_chunk.insert_parent_child_ import disease_parent_chuck_table


def fetch_all_child_chunks() -> list[dict]:
    """取出所有子块的 document 和 metadata，供关键词(BM25)检索使用。"""
    embedding_table = Table("langchain_pg_embedding", MetaData(), autoload_with=engine)
    statement = select(
        embedding_table.c.id,
        embedding_table.c.document,
        embedding_table.c.cmetadata,
    )
    with engine.begin() as conn:
        rows = conn.execute(statement).mappings().all()
    return [dict(row) for row in rows]


def find_parent_ids_by_diseases(disease_list: Iterable[str]) -> list[str]:
    """根据病名查出对应的父块 id（一个病名可能有多个父块）。"""
    statement = select(disease_parent_chuck_table.c.id).where(
        disease_parent_chuck_table.c.disease.in_(disease_list)
    )
    with engine.begin() as conn:
        return list(conn.execute(statement).scalars().all())


def find_parent_chunks_by_ids(parent_ids: Iterable[str]) -> list[dict]:
    """根据父块 id 批量查询父块内容。"""
    statement = select(disease_parent_chuck_table).where(
        disease_parent_chuck_table.c.id.in_(parent_ids)
    )
    with engine.begin() as conn:
        rows = conn.execute(statement).mappings().all()
    return [dict(row) for row in rows]
