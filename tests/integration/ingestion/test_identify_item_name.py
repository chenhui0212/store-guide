from graphs.ingestion.nodes.identify_item_name import identify_item_name


def test_identify_item_name(rs12_pdf, rs12_chunks):
    result = identify_item_name({
        "file_path": str(rs12_pdf),
        "file_title": rs12_pdf.stem,
        "chunks": rs12_chunks,
    })

    assert "RS-12" in result["item_name"]
    assert all(chunk.metadata["item_name"] == result["item_name"] for chunk in rs12_chunks)
