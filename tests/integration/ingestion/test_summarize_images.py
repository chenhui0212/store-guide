from graphs.ingestion.nodes.summarize_images import summarize_images
from utils.images import find_data_images


def test_summarize_images(fixtures_dir, rs12_pdf):
    md_path = fixtures_dir / "markdown" / f"{rs12_pdf.stem}.md"
    result = summarize_images({
        "file_path": str(rs12_pdf),
        "file_title": rs12_pdf.stem,
        "markdown_content": md_path.read_text(encoding="utf-8"),
    })

    images = find_data_images(result["markdown_content"])
    assert images, "没有找到图片"
    assert all(image.alt.strip() for image in images), "存在没有简介的图片"
