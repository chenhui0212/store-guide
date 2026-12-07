from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from core.graphs.query.nodes.generate_answer import generate_answer
from core.graphs.query.nodes.rerank_chunks import rerank_chunks
from core.graphs.query.nodes.resolve_item_name import resolve_item_name
from core.graphs.query.nodes.retrieve_chunks import retrieve_chunks
from core.graphs.query.nodes.retrieve_hyde_chunks import retrieve_hyde_chunks
from core.graphs.query.nodes.retrieve_web_chunks import retrieve_web_chunks
from core.graphs.query.nodes.rrf_merge import rrf_merge
from core.graphs.query.state import QueryState

_RETRIEVAL_NODES = ("retrieve_chunks", "retrieve_hyde_chunks", "retrieve_web_chunks")


def _route_retrieval(state: QueryState) -> list[str]:
    matches = state.get("item_matches", [])
    if matches and all(match["confirmed"] for match in matches):
        return list(_RETRIEVAL_NODES)
    return ["generate_answer"]


def build_query_graph() -> CompiledStateGraph:
    builder = StateGraph(QueryState)
    builder.add_node("resolve_item_name", resolve_item_name, metadata={"label": "识别查询商品"})
    builder.add_node("retrieve_chunks", retrieve_chunks, metadata={"label": "混合向量检索"})
    builder.add_node("retrieve_hyde_chunks", retrieve_hyde_chunks, metadata={"label": "假设性文档检索"})
    builder.add_node("retrieve_web_chunks", retrieve_web_chunks, metadata={"label": "网络检索"})
    builder.add_node("rrf_merge", rrf_merge, metadata={"label": "RRF 文档块融合"})
    builder.add_node("rerank_chunks", rerank_chunks, metadata={"label": "BGE 文档块重排"})
    builder.add_node("generate_answer", generate_answer, metadata={"label": "生成答案"})

    builder.add_edge(START, "resolve_item_name")
    builder.add_conditional_edges("resolve_item_name", _route_retrieval, [*_RETRIEVAL_NODES, "generate_answer"])
    builder.add_edge([*_RETRIEVAL_NODES], "rrf_merge")
    builder.add_edge("rrf_merge", "rerank_chunks")
    builder.add_edge("rerank_chunks", "generate_answer")
    builder.add_edge("generate_answer", END)
    return builder.compile()
