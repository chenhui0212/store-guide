from core.graphs.query.nodes.resolve_item_name import resolve_item_name


def test_resolve_item_name():
    """测试提取商品名"""
    result = resolve_item_name({
        "question": "请问 RS-12 万用表尺寸多少"
    })

    assert result["item_matches"]
