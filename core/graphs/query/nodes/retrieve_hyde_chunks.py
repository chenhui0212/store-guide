from langchain_core.documents import Document
from langchain_core.messages import HumanMessage, SystemMessage
from pymilvus import MilvusException

from core import config
from core.exceptions import LLMError, EmbeddingError, SearchError
from core.graphs.query.state import QueryState
from infrastructure.models.chat import chat_llm
from infrastructure.models.embedding import encode_embedding_query
from infrastructure.storage.milvus_embedding_store import get_embedding_store_client
from prompts.query_prompts import HYDE_SYSTEM_PROMPT, HYDE_USER_PROMPT


def retrieve_hyde_chunks(state: QueryState) -> dict[str, list[Document]]:
    """假设性文档检索商品文档块"""
    item_names = [match["confirmed"] for match in state["item_matches"]]
    hyde_query = _generate_hyde_query(state["resolved_question"], item_names)
    try:
        dense_vector, sparse_vector = encode_embedding_query(hyde_query)
    except Exception as e:
        raise EmbeddingError(f"查询问题向量化失败: {e}", node_name="retrieve_hyde_chunks") from e

    try:
        store = get_embedding_store_client()
        chunks = []
        for item_name in item_names:
            hits = store.search_chunks(
                dense_vector, sparse_vector, [item_name],
                limit=config.CHUNK_SEARCH_LIMIT
            )
            chunks.extend(hits)
    except MilvusException as e:
        raise SearchError(f"文档块检索失败: {e}", node_name="retrieve_hyde_chunks") from e

    return {"hyde_chunks": chunks}


def _generate_hyde_query(question: str, item_names: list[str]) -> str:
    try:
        result = chat_llm.invoke([
            SystemMessage(HYDE_SYSTEM_PROMPT),
            HumanMessage(HYDE_USER_PROMPT.format(
                item_names="、".join(item_names),
                question=question,
            )),
        ])
        return result.text.strip() or question
    except Exception as e:
        raise LLMError(f"生成假设性文档失败: {e}", node_name="retrieve_hyde_chunks") from e
