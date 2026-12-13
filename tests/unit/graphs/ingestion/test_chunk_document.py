from graphs.ingestion.nodes.chunk_document import chunk_document


def test_chunk_document_with_md(fixtures_dir, rs12_pdf):
    md_path = fixtures_dir / "markdown" / f"{rs12_pdf.stem}_upload_images.md"
    result = chunk_document({
        "file_path": str(rs12_pdf),
        "file_title": rs12_pdf.stem,
        "markdown_content": md_path.read_text(encoding="utf-8"),
    })

    chunks = result["chunks"]
    assert chunks
    for index, chunk in enumerate(chunks):
        assert chunk.page_content.strip()
        assert chunk.metadata["chunk_index"] == index
        assert chunk.metadata["file_title"] == rs12_pdf.stem
