from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field
from pymilvus.exceptions import MilvusException

import core.config as config
from core.exceptions import EmbeddingError, LLMError, SearchError
from core.graphs.query.state import ItemCandidate, ItemMatch, QueryState
from infrastructure.models.chat import chat_llm
from infrastructure.models.embedding import embed_func
from infrastructure.storage.milvus_embedding_store import get_embedding_store_client
from prompts.query_prompts import ITEM_MENTIONS_SYSTEM_PROMPT, ITEM_MENTIONS_USER_PROMPT


class ItemMentionExtraction(BaseModel):
    mentions: list[str] = Field(description="用户问题原文中的商品名或型号")


item_mentions_extractor = chat_llm.with_structured_output(
    ItemMentionExtraction,
    method="function_calling",
)


def resolve_item_name(state: QueryState) -> dict[str, Any]:
    """识别查询中的商品名"""
    item_mentions = _extract_item_mentions(state["question"])
    item_matches: list[ItemMatch] = []
    try:
        for mention in item_mentions:
            items = _find_similar_items(mention)
            confirmed = _confirm_item(mention, items)
            options = []
            if confirmed is None:
                options = [item for item in items if item["score"] >= config.ITEM_OPTION_MIN_SCORE]
            item_matches.append({
                "mention": mention,
                "confirmed": confirmed,
                "options": options[:config.ITEM_OPTION_LIMIT],
            })
    except MilvusException as e:
        raise SearchError(f"查询商品名失败: {e}", node_name="resolve_item_name") from e

    return {"item_matches": item_matches}


def _extract_item_mentions(question: str) -> list[str]:
    try:
        result: ItemMentionExtraction = item_mentions_extractor.invoke([
            SystemMessage(ITEM_MENTIONS_SYSTEM_PROMPT),
            HumanMessage(
                ITEM_MENTIONS_USER_PROMPT.format(
                    question=question,
                    chat_history="暂无历史对话",
                )
            ),
        ])
        return result.mentions
    except Exception as e:
        raise LLMError(f"查询商品名提取失败: {e}", node_name="resolve_item_name") from e


def _find_similar_items(mention: str) -> list[ItemCandidate]:
    try:
        vectors = embed_func.encode_queries([mention])
        dense_vector = vectors["dense"][0].tolist()
        sparse_row = vectors["sparse"].tocsr()
        sparse_vector = dict(zip(sparse_row.indices.tolist(), sparse_row.data.tolist(), strict=True))
    except Exception as e:
        raise EmbeddingError(f"查询商品名向量化失败: {e}", node_name="resolve_item_name") from e

    client = get_embedding_store_client()
    hits = client.search_item_names(dense_vector, sparse_vector, weight=(0.5, 0.5), limit=config.ITEM_SEARCH_LIMIT)
    return [{"item_name": name, "score": score} for name, score in hits]


def _confirm_item(mention: str, items: list[ItemCandidate]) -> ItemCandidate | None:
    if not items:
        return None

    mention_key = _name_key(mention)
    for item in items:
        if item["score"] < config.ITEM_CONFIRM_MIN_SCORE:
            break
        if _name_key(item["item_name"]) == mention_key:
            return item

    top = items[0]
    if top["score"] < config.ITEM_CONFIRM_MIN_SCORE:
        return None
    if len(items) > 1 and top["score"] - items[1]["score"] < config.ITEM_CONFIRM_MIN_GAP:
        return None
    return top


def _name_key(text: str) -> str:
    return "".join(text.casefold().split())
