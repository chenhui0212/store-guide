from typing import Required, TypedDict


class ItemCandidate(TypedDict):
    item_name: str
    score: float


class ItemMatch(TypedDict):
    mention: str
    confirmed: ItemCandidate | None
    options: list[ItemCandidate]


class QueryState(TypedDict, total=False):
    """查询图状态"""

    question: Required[str]
    item_matches: list[ItemMatch]
