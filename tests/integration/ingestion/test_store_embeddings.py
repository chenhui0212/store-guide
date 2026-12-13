import core.config as config
from graphs.ingestion.nodes.embed_document import embed_document
from graphs.ingestion.nodes.store_embeddings import store_embeddings


def test_store_embeddings(milvus_client, rs12_document):
    vectors = embed_document(rs12_document)
    store_embeddings({**rs12_document, **vectors})

    items = milvus_client.query(config.MILVUS_ITEM_NAME_COLLECTION, output_fields=["item_name"], limit=1)
    assert items and items[0]["item_name"] == rs12_document["item_name"]
    chunks = milvus_client.query(config.MILVUS_CHUNK_COLLECTION, output_fields=["count(*)"])
    assert chunks[0]["count(*)"] == len(rs12_document["chunks"])
