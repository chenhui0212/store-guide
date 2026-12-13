from functools import cache

from langchain_deepseek import ChatDeepSeek
from pydantic import BaseModel

import core.config as config
from infrastructure.models import cached_model


@cached_model
def get_chat_model() -> ChatDeepSeek:
    return ChatDeepSeek(
        model=config.CHAT_MODEL,
        temperature=0,
        extra_body={"thinking": {"type": "disabled"}},
    )


@cache
def get_structured_chat_model(schema: type[BaseModel]):
    return get_chat_model().with_structured_output(schema, method="function_calling")
