from core.callbacks.node_logging import NodeLoggingCallback
from core.graphs.query.graph import build_query_graph


def test_query_graph():
    graph = build_query_graph()
    state = {"question": "查询H3C LA2608室内无线网关的规格"}
    result = graph.invoke(state, config={"callbacks": [NodeLoggingCallback()]})
    print(result)
