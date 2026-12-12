import logging

from langchain_core.documents import Document
from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel
from pymilvus.exceptions import MilvusException

import core.config as config
from core.exceptions import EmbeddingError, SearchError, LLMError
from core.graphs.query.events import report_query_progress
from core.graphs.query.state import QueryState
from infrastructure.models.chat import chat_llm
from infrastructure.models.embedding import encode_embedding_query
from infrastructure.storage.milvus_embedding_store import get_embedding_store_client
from prompts.query_prompts import QUERY_REWRITE_SYSTEM_PROMPT, QUERY_REWRITE_USER_PROMPT

logger = logging.getLogger(__name__)


class QueryRewrite(BaseModel):
    retrieval_query: str


query_rewriter = chat_llm.with_structured_output(
    QueryRewrite,
    method="function_calling"
)


def retrieve_chunks(state: QueryState) -> dict[str, str | list[Document]]:
    """检索商品文档块"""
    report_query_progress("running", "正在检索商品资料")
    item_names = [match["confirmed"] for match in state["item_matches"]]
    retrieval_query = _rewrite_query(state["resolved_question"], item_names)
    try:
        dense_vector, sparse_vector = encode_embedding_query(retrieval_query)
    except Exception as e:
        raise EmbeddingError(f"查询问题向量化失败: {e}", node_name="retrieve_chunks") from e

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
        raise SearchError(f"文档块检索失败: {e}", node_name="retrieve_chunks") from e

    return {"retrieved_chunks": chunks}


def _rewrite_query(question: str, item_names: list[str]) -> str:
    try:
        result: QueryRewrite = query_rewriter.invoke([
            SystemMessage(QUERY_REWRITE_SYSTEM_PROMPT),
            HumanMessage(QUERY_REWRITE_USER_PROMPT.format(
                item_names="、".join(item_names),
                question=question,
            )),
        ])
        return result.retrieval_query.strip() or question
    except Exception as e:
        raise LLMError(f"查询问题改写失败: {e}", node_name="retrieve_chunks") from e
