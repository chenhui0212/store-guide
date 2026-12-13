from graphs.ingestion.nodes.embed_document import embed_document


def test_embed_document(rs12_document):
    result = embed_document(rs12_document)

    assert result["item_name_dense_embedding"]
    assert result["item_name_sparse_embedding"]
    assert len(result["chunk_dense_embeddings"]) == len(rs12_document["chunks"])
    assert len(result["chunk_sparse_embeddings"]) == len(rs12_document["chunks"])
