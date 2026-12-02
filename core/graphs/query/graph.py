from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from core.graphs.query.nodes.resolve_item_name import resolve_item_name
from core.graphs.query.state import QueryState


def build_query_graph() -> CompiledStateGraph:
    builder = StateGraph(QueryState)
    builder.add_node("resolve_item_name", resolve_item_name, metadata={"label": "识别查询商品"})
    builder.add_edge(START, "resolve_item_name")
    builder.add_edge("resolve_item_name", END)
    return builder.compile()
