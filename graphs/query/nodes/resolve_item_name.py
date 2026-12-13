from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

import core.config as config
from core.exceptions import LLMError
from domain.item_matching import ItemMatch, ItemMention, match_item
from graphs.query.events import report_query_progress
from graphs.query.state import QueryState
from infrastructure.models.chat import get_structured_chat_model
from infrastructure.storage.postgres_chat_store import get_chat_history_store
from prompts.query import ITEM_MENTIONS_SYSTEM_PROMPT, ITEM_MENTIONS_USER_PROMPT
from retrieval.hybrid_search import search_item_names


class ItemMentionExtraction(BaseModel):
    mentions: list[ItemMention] = Field(description="当前问题或历史消息中涉及的商品")
    resolved_question: str = Field(default="", description="根据历史对话补全指代和省略后的当前问题")


def resolve_item_name(state: QueryState) -> dict[str, Any]:
    """识别查询中的商品名"""
    report_query_progress("running", "正在识别查询商品")
    chat_history = _get_chat_history(state)
    extracted = _extract_item_mentions(state["question"], chat_history)
    item_matches: list[ItemMatch] = []
    report_query_progress("running", "正在确认商品名")
    for mention in extracted.mentions:
        candidates = search_item_names(mention.name, limit=config.ITEM_SEARCH_LIMIT)
        item_matches.append(match_item(mention, candidates))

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
        return get_structured_chat_model(ItemMentionExtraction).invoke([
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
