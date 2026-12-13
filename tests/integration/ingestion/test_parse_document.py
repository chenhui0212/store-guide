from graphs.ingestion.nodes.parse_document import parse_document


def test_parse_document_with_pdf(la2608_pdf):
    result = parse_document({
        "file_path": str(la2608_pdf),
        "file_title": la2608_pdf.stem,
    })

    assert "H3C LA2608 室内无线网关" in result["markdown_content"]
