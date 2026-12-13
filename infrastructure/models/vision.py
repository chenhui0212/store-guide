from langchain_openai import ChatOpenAI

import core.config as config
from infrastructure.models import cached_model


@cached_model
def get_vision_model() -> ChatOpenAI:
    return ChatOpenAI(
        model=config.DASHSCOPE_VLM_MODEL,
        api_key=config.DASHSCOPE_API_KEY,
        base_url=config.DASHSCOPE_API_BASE or None,
        temperature=0,
    )
