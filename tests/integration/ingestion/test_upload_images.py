import core.config as config
from graphs.ingestion.nodes.upload_images import upload_images
from utils.images import find_data_images


def test_upload_images(fixtures_dir, rs12_pdf, image_bucket):
    md_path = fixtures_dir / "markdown" / f"{rs12_pdf.stem}_summarize_images.md"
    result = upload_images({
        "file_path": str(rs12_pdf),
        "file_title": rs12_pdf.stem,
        "markdown_content": md_path.read_text(encoding="utf-8"),
    })

    markdown = result["markdown_content"]
    scheme = "https" if config.MINIO_SECURE else "http"
    assert f"{scheme}://{config.MINIO_ENDPOINT}/{image_bucket}/" in markdown
    assert not find_data_images(markdown)
