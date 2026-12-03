from core.graphs.query.nodes.retrieve_chunks import retrieve_chunks


def test_retrieve_chunks():
    """测试检索商品文档"""
    result = retrieve_chunks({
        "question": "请问 RS-12 数字万用表的尺寸是多少",
        "item_matches": [
            {"mention": "RS-12 万用表", "confirmed": "RS-12 数字万用表", "options": []}
        ],
    })

    assert result["retrieved_chunks"]
