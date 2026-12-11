import re
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field
from pymilvus.exceptions import MilvusException

import core.config as config
from core.exceptions import EmbeddingError, LLMError, SearchError
from core.graphs.query.events import report_query_progress
from core.graphs.query.state import ItemCandidate, ItemMatch, QueryState
from infrastructure.models.chat import chat_llm
from infrastructure.models.embedding import encode_embedding_query
from infrastructure.storage.milvus_embedding_store import get_embedding_store_client
from infrastructure.storage.postgres_chat_store import get_chat_history_store
from prompts.query_prompts import ITEM_MENTIONS_SYSTEM_PROMPT, ITEM_MENTIONS_USER_PROMPT

# 匹配包含字母和至少两位连续数字的完整型号
_MODEL_NUMBER = re.compile(
    r"(?<![a-z0-9])(?=[a-z0-9-]*[a-z])(?=[a-z0-9-]*[0-9]{2})"
    r"[a-z0-9]+(?:-[a-z0-9]+)*(?:[ \t]+gen[ \t]*[0-9]+(?![a-z0-9-]))?",
    re.IGNORECASE | re.ASCII,
)


class ItemMention(BaseModel):
    name: str = Field(description="当前问题或历史消息中的商品称呼，保留已给出的型号")
    model_number: str | None = Field(default=None, description="该商品已明确给出的完整型号")


class ItemMentionExtraction(BaseModel):
    mentions: list[ItemMention] = Field(description="当前问题或历史消息中涉及的商品")
    resolved_question: str = Field(default="", description="根据历史对话补全指代和省略后的当前问题")


item_mentions_extractor = chat_llm.with_structured_output(
    ItemMentionExtraction,
    method="function_calling",
)


def resolve_item_name(state: QueryState) -> dict[str, Any]:
    """识别查询中的商品名"""
    report_query_progress("running", "正在识别查询商品")
    chat_history = _get_chat_history(state)
    extracted = _extract_item_mentions(state["question"], chat_history)
    item_matches: list[ItemMatch] = []
    try:
        report_query_progress("running", "正在确认商品名")
        for mention in extracted.mentions:
            item_matches.append(_match_item(mention))
    except MilvusException as e:
        raise SearchError(f"查询商品名失败: {e}", node_name="resolve_item_name") from e

    return {
        "item_matches": item_matches,
        "chat_history": chat_history,
        "resolved_question": extracted.resolved_question.strip() or state["question"],
    }


def _get_chat_history(state: QueryState) -> str:
    chat_history = "暂无历史对话"
    user_id = state.get("user_id")
    session_id = state.get("session_id")
    if user_id is not None and session_id is not None and config.CHAT_HISTORY_TURNS > 0:
        turns = get_chat_history_store().list_turns(
            session_id, user_id=user_id, limit=config.CHAT_HISTORY_TURNS,
        )
        if turns:
            chat_history = "\n\n".join(
                f"用户：{turn.question[:200]}\n助手：{turn.answer[:600]}"
                for turn in reversed(turns)
            )
    return chat_history


def _extract_item_mentions(question: str, chat_history: str) -> ItemMentionExtraction:
    try:
        return item_mentions_extractor.invoke([
            SystemMessage(ITEM_MENTIONS_SYSTEM_PROMPT),
            HumanMessage(
                ITEM_MENTIONS_USER_PROMPT.format(
                    question=question,
                    chat_history=chat_history,
                )
            ),
        ])
    except Exception as e:
        raise LLMError(f"查询商品名提取失败: {e}", node_name="resolve_item_name") from e


def _match_item(mention: ItemMention) -> ItemMatch:
    items = _find_similar_items(mention.name)
    confirmed = _confirm_item(mention, items)
    options = []
    if confirmed is None:
        options = [item for item in items if item["score"] >= config.ITEM_OPTION_MIN_SCORE]
    return ItemMatch(
        mention=mention.name,
        confirmed=confirmed["item_name"] if confirmed else None,
        options=[item["item_name"] for item in options[:config.ITEM_OPTION_LIMIT]],
    )


def _find_similar_items(mention: str) -> list[ItemCandidate]:
    try:
        dense_vector, sparse_vector = encode_embedding_query(mention.upper())
    except Exception as e:
        raise EmbeddingError(f"查询商品名向量化失败: {e}", node_name="resolve_item_name") from e

    client = get_embedding_store_client()
    hits = client.search_item_names(dense_vector, sparse_vector, limit=config.ITEM_SEARCH_LIMIT)
    return [ItemCandidate(item_name=hit["entity"]["item_name"], score=hit["distance"]) for hit in hits]


def _confirm_item(mention: ItemMention, items: list[ItemCandidate]) -> ItemCandidate | None:
    if not items:
        return None

    mention_key = _name_key(mention.name)
    for item in items:
        if item["score"] < config.ITEM_CONFIRM_MIN_SCORE:
            break
        if _name_key(item["item_name"]) == mention_key:
            return item

    top = items[0]
    if top["score"] < config.ITEM_CONFIRM_MIN_SCORE:
        return _confirm_item_by_model_number(mention, items)
    if len(items) > 1 and top["score"] - items[1]["score"] < config.ITEM_CONFIRM_MIN_GAP:
        return _confirm_item_by_model_number(mention, items)
    return top


def _confirm_item_by_model_number(mention: ItemMention, items: list[ItemCandidate]) -> ItemCandidate | None:
    model_key = _name_key(mention.model_number or "")
    if not model_key:
        return None

    for item in items:
        if item["score"] < config.ITEM_OPTION_MIN_SCORE:
            break
        models = _MODEL_NUMBER.finditer(item["item_name"])
        if any(_name_key(model.group()) == model_key for model in models):
            return item
    return None


def _name_key(text: str) -> str:
    return "".join(text.casefold().split())
