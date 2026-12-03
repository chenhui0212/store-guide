from core.callbacks.node_logging import NodeLoggingCallback
from core.graphs.query.graph import build_query_graph


def test_query_graph():
    graph = build_query_graph()
    state = {"question": "请问 RS-12 数字万用表如何测量电阻"}
    result = graph.invoke(state, config={"callbacks": [NodeLoggingCallback()]})
    print(result)
