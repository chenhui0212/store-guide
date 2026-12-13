def test_parse_pdf(rs12_pdf):
    from mineru import parse

    result = parse(rs12_pdf, tier="advanced", image_analysis=False)

    assert "RS-12" in result.markdown()
