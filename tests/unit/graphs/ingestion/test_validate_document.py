import pytest

from core.exceptions import StateFieldError
from graphs.ingestion.nodes.validate_document import validate_document


def test_validate_document_with_pdf(la2608_pdf):
    result = validate_document({"file_path": str(la2608_pdf)})

    assert result["file_title"] == la2608_pdf.stem


def test_validate_document_with_empty_file_path():
    with pytest.raises(StateFieldError, match="文件路径不能为空") as exc_info:
        validate_document({})

    assert exc_info.value.node_name == "validate_document"
    assert exc_info.value.field_name == "file_path"


def test_validate_document_with_invalid_file(tmp_path):
    with pytest.raises(StateFieldError, match="文件不存在") as exc_info:
        validate_document({"file_path": str(tmp_path / "invalid_file.pdf")})

    assert exc_info.value.node_name == "validate_document"
    assert exc_info.value.field_name == "file_path"
