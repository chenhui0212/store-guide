from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from core.graphs.ingestion.nodes.chunk_document import chunk_document
from core.graphs.ingestion.nodes.embed_document import embed_document
from core.graphs.ingestion.nodes.identify_item_name import identify_item_name
from core.graphs.ingestion.nodes.parse_document import parse_document
from core.graphs.ingestion.nodes.store_embeddings import store_embeddings
from core.graphs.ingestion.nodes.summarize_images import summarize_images
from core.graphs.ingestion.nodes.upload_images import upload_images
from core.graphs.ingestion.nodes.validate_request import validate_request
from core.graphs.ingestion.state import IngestionState


def build_ingestion_graph() -> CompiledStateGraph:
    builder = StateGraph(IngestionState)
    builder.add_node("validate_request", validate_request, metadata={"label": "校验文件"})
    builder.add_node("parse_document", parse_document, metadata={"label": "解析文档"})
    builder.add_node("summarize_images", summarize_images, metadata={"label": "生成图片摘要"})
    builder.add_node("upload_images", upload_images, metadata={"label": "上传图片"})
    builder.add_node("chunk_document", chunk_document, metadata={"label": "切分文档"})
    builder.add_node("identify_item_name", identify_item_name, metadata={"label": "识别产品名称"})
    builder.add_node("embed_document", embed_document, metadata={"label": "生成向量"})
    builder.add_node("store_embeddings", store_embeddings, metadata={"label": "写入向量库"})

    builder.add_edge(START, "validate_request")
    builder.add_edge("validate_request", "parse_document")
    builder.add_edge("parse_document", "summarize_images")
    builder.add_edge("summarize_images", "upload_images")
    builder.add_edge("upload_images", "chunk_document")
    builder.add_edge("chunk_document", "identify_item_name")
    builder.add_edge("identify_item_name", "embed_document")
    builder.add_edge("embed_document", "store_embeddings")
    builder.add_edge("store_embeddings", END)

    return builder.compile()
