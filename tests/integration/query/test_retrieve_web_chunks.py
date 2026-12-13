import pytest

import core.config as config
from graphs.query.nodes.retrieve_web_chunks import retrieve_web_chunks


@pytest.mark.skipif(not config.TAVILY_API_KEY, reason="未配置 TAVILY_API_KEY")
def test_retrieve_web_chunks():
    question = "请问 RS-12 数字万用表如何测量电阻"
    result = retrieve_web_chunks({"question": question, "resolved_question": question})

    assert result["web_chunks"]
