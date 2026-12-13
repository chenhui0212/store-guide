"""对查询文本向量化，按商品检索手册内容。"""
from langchain_core.documents import Document
from pymilvus.exceptions import MilvusException

from core.exceptions import EmbeddingError, SearchError
from domain.item_matching import ItemCandidate
from infrastructure.models.embedding import encode_embedding_query
from infrastructure.storage.milvus_embedding_store import get_embedding_store_client


def search_item_names(mention: str, *, limit: int) -> list[ItemCandidate]:
    """商品名和导入时一样转为大写，返回 Milvus 原始排名和评分。"""
    try:
        dense, sparse = encode_embedding_query(mention.upper())
    except Exception as error:
        raise EmbeddingError(f"查询商品名向量化失败: {error}", node_name="resolve_item_name") from error

    try:
        hits = get_embedding_store_client().search_item_names(dense, sparse, limit=limit)
    except MilvusException as error:
        raise SearchError(f"查询商品名失败: {error}", node_name="resolve_item_name") from error
    return [ItemCandidate(item_name=hit["entity"]["item_name"], score=hit["distance"]) for hit in hits]


def search_chunks(query: str, item_names: list[str], limit: int, *, node_name: str = "") -> list[Document]:
    """每条查询只向量化一次，每件商品独立取前 limit 个文档块。"""
    try:
        dense, sparse = encode_embedding_query(query)
    except Exception as error:
        raise EmbeddingError(f"查询问题向量化失败: {error}", node_name=node_name) from error

    try:
        store = get_embedding_store_client()
        chunks = []
        for name in item_names:
            chunks.extend(store.search_chunks(dense, sparse, [name], limit=limit))
        return chunks
    except MilvusException as error:
        raise SearchError(f"文档块检索失败: {error}", node_name=node_name) from error
