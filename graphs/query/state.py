from typing import Required, TypedDict
from uuid import UUID

from langchain_core.documents import Document

from domain.chat import AnswerType
from domain.item_matching import ItemMatch


class QueryState(TypedDict, total=False):
    """查询图状态"""

    user_id: UUID

    session_id: UUID

    task_id: UUID

    question: Required[str]

    resolved_question: str

    chat_history: str

    item_matches: list[ItemMatch]

    # ===== 检索数据 =====

    retrieved_chunks: list[Document]

    hyde_chunks: list[Document]

    web_chunks: list[Document]

    rrf_chunks: list[Document]

    reranked_chunks: list[Document]

    answer: str

    answer_type: AnswerType
