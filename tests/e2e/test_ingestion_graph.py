import core.config as config
from graphs.callbacks.node_logging import NodeLoggingCallback
from graphs.ingestion.graph import build_ingestion_graph


def test_ingestion_graph_with_pdf(la2608_pdf, milvus_client, image_bucket):
    graph = build_ingestion_graph()
    state = {"file_path": str(la2608_pdf)}
    result = graph.invoke(state, config={"callbacks": [NodeLoggingCallback()]})

    assert "H3C LA2608 室内无线网关" in result["markdown_content"]
    assert result["chunks"]
    stored = milvus_client.query(config.MILVUS_CHUNK_COLLECTION, output_fields=["count(*)"])
    assert stored[0]["count(*)"] == len(result["chunks"])
