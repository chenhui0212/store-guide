from graphs.query.nodes.retrieve_hyde_chunks import retrieve_hyde_chunks


def test_retrieve_hyde_chunks(indexed_rs12_name):
    question = "请问 RS-12 数字万用表如何测量电阻"
    result = retrieve_hyde_chunks({
        "question": question,
        "resolved_question": question,
        "item_matches": [
            {"mention": "RS-12 万用表", "confirmed": indexed_rs12_name, "options": []}
        ],
    })

    chunks = result["hyde_chunks"]
    assert chunks
    assert all(chunk.metadata["item_name"] == indexed_rs12_name for chunk in chunks)
