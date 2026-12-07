from typing import Required, TypedDict

from langchain_core.documents import Document


class ItemCandidate(TypedDict):
    item_name: str
    score: float


class ItemMatch(TypedDict):
    mention: str
    confirmed: str | None
    options: list[str]


class QueryState(TypedDict, total=False):
    """查询图状态"""

    question: Required[str]

    item_matches: list[ItemMatch]

    # ===== 检索数据 =====

    retrieved_chunks: list[Document]

    hyde_chunks: list[Document]

    web_chunks: list[Document]

    rrf_chunks: list[Document]

    reranked_chunks: list[Document]

    answer: str
