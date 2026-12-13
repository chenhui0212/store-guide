from graphs.query.nodes.resolve_item_name import resolve_item_name


def test_resolve_item_name(indexed_rs12_name):
    result = resolve_item_name({"question": "请问 RS-12 万用表尺寸多少"})

    assert [match["confirmed"] for match in result["item_matches"]] == [indexed_rs12_name]
    assert result["resolved_question"].strip()
