from core.graphs.query.nodes.retrieve_web_chunks import retrieve_web_chunks


def test_retrieve_web_chunks():
    """测试检索商品文档"""
    result = retrieve_web_chunks({
        "question": "请问 RS-12 数字万用表如何测量电阻",
        "item_matches": [
            {"mention": "RS-12 万用表", "confirmed": "RS-12 数字万用表", "options": []}
        ],
    })

    assert result["web_chunks"]
