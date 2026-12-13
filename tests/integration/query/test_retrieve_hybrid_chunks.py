from graphs.query.nodes.retrieve_hybrid_chunks import retrieve_hybrid_chunks


def test_retrieve_hybrid_chunks(indexed_rs12_name):
    question = "请问 RS-12 数字万用表的尺寸是多少"
    result = retrieve_hybrid_chunks({
        "question": question,
        "resolved_question": question,
        "item_matches": [
            {"mention": "RS-12 万用表", "confirmed": indexed_rs12_name, "options": []}
        ],
    })

    chunks = result["retrieved_chunks"]
    assert chunks
    assert all(chunk.metadata["item_name"] == indexed_rs12_name for chunk in chunks)
