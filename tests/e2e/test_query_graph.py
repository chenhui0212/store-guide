from graphs.callbacks.node_logging import NodeLoggingCallback
from graphs.query.graph import build_query_graph


def test_query_graph(indexed_rs12_name):
    graph = build_query_graph()
    state = {"question": "请问 RS-12 数字万用表如何测量电阻"}
    result = graph.invoke(state, config={"callbacks": [NodeLoggingCallback()]})

    assert [match["confirmed"] for match in result["item_matches"]] == [indexed_rs12_name]
    assert result["reranked_chunks"]
    assert "电阻" in result["answer"]
