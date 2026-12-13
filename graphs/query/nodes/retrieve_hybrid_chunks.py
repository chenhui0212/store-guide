from langchain_core.documents import Document
from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel

import core.config as config
from core.exceptions import LLMError
from graphs.query.events import report_query_progress
from graphs.query.state import QueryState
from infrastructure.models.chat import get_structured_chat_model
from prompts.query import QUERY_REWRITE_SYSTEM_PROMPT, QUERY_REWRITE_USER_PROMPT
from retrieval.hybrid_search import search_chunks


class QueryRewrite(BaseModel):
    retrieval_query: str


def retrieve_hybrid_chunks(state: QueryState) -> dict[str, list[Document]]:
    """检索商品文档块"""
    report_query_progress("running", "正在检索商品资料")
    item_names = [match["confirmed"] for match in state["item_matches"]]
    retrieval_query = _rewrite_query(state["resolved_question"], item_names)
    chunks = search_chunks(
        retrieval_query, item_names, limit=config.CHUNK_SEARCH_LIMIT, node_name="retrieve_hybrid_chunks",
    )
    return {"retrieved_chunks": chunks}


def _rewrite_query(question: str, item_names: list[str]) -> str:
    try:
        result: QueryRewrite = get_structured_chat_model(QueryRewrite).invoke([
            SystemMessage(QUERY_REWRITE_SYSTEM_PROMPT),
            HumanMessage(QUERY_REWRITE_USER_PROMPT.format(
                item_names="、".join(item_names),
                question=question,
            )),
        ])
        return result.retrieval_query.strip() or question
    except Exception as e:
        raise LLMError(f"查询问题改写失败: {e}", node_name="retrieve_hybrid_chunks") from e
