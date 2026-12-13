import re
from typing import TypedDict

from pydantic import BaseModel, Field

import core.config as config

# 匹配含字母和至少两位连续数字的型号，允许连字符。
_MODEL_NUMBER = re.compile(
    r"(?<![a-z0-9])(?=[a-z0-9-]*[a-z])(?=[a-z0-9-]*[0-9]{2})"
    r"[a-z0-9]+(?:-[a-z0-9]+)*",
    re.IGNORECASE | re.ASCII,
)


class ItemMention(BaseModel):
    name: str = Field(description="当前问题或历史消息中的商品称呼，保留已给出的型号")
    model_number: str | None = Field(default=None, description="该商品已明确给出的完整型号")


class ItemCandidate(TypedDict):
    item_name: str
    score: float


class ItemMatch(TypedDict):
    mention: str
    confirmed: str | None
    options: list[str]


def match_item(mention: ItemMention, items: list[ItemCandidate]) -> ItemMatch:
    """按检索得分降序处理候选商品，优先使用名称和评分，再核对型号。"""
    confirmed = _confirm_item(mention, items)
    options = []
    if confirmed is None:
        options = [item for item in items if item["score"] >= config.ITEM_OPTION_MIN_SCORE]
    return ItemMatch(
        mention=mention.name,
        confirmed=confirmed["item_name"] if confirmed else None,
        options=[item["item_name"] for item in options[:config.ITEM_OPTION_LIMIT]],
    )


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
