from langchain_core.documents import Document
from langchain_core.messages import HumanMessage, SystemMessage

import core.config as config
from core.exceptions import LLMError
from graphs.query.state import QueryState
from infrastructure.models.chat import get_chat_model
from prompts.query import HYDE_SYSTEM_PROMPT, HYDE_USER_PROMPT
from retrieval.hybrid_search import search_chunks


def retrieve_hyde_chunks(state: QueryState) -> dict[str, list[Document]]:
    """假设性文档检索商品文档块"""
    item_names = [match["confirmed"] for match in state["item_matches"]]
    hyde_query = _generate_hyde_query(state["resolved_question"], item_names)
    chunks = search_chunks(hyde_query, item_names, limit=config.CHUNK_SEARCH_LIMIT, node_name="retrieve_hyde_chunks")
    return {"hyde_chunks": chunks}


def _generate_hyde_query(question: str, item_names: list[str]) -> str:
    try:
        result = get_chat_model().invoke([
            SystemMessage(HYDE_SYSTEM_PROMPT),
            HumanMessage(HYDE_USER_PROMPT.format(
                item_names="、".join(item_names),
                question=question,
            )),
        ])
        return result.text.strip() or question
    except Exception as e:
        raise LLMError(f"生成假设性文档失败: {e}", node_name="retrieve_hyde_chunks") from e
