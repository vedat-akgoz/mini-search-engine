from app.crawler.parser import parse_html


def test_parse_html_extracts_title_text_and_links():
    html = """
    <html>
      <head>
        <title>Example Page</title>
        <style>.hidden { display:none; }</style>
        <script>console.log("ignore me");</script>
      </head>
      <body>
        <h1>Hello World</h1>
        <p>This is a test page.</p>
        <a href="/about">About</a>
        <a href="https://example.com/contact#team">Contact</a>
      </body>
    </html>
    """

    parsed = parse_html(html, base_url="https://example.com")

    assert parsed.title == "Example Page"
    assert "Hello World" in parsed.text
    assert "This is a test page." in parsed.text
    assert "ignore me" not in parsed.text

    assert parsed.links == [
        "https://example.com/about",
        "https://example.com/contact",
    ]


def test_parse_html_ignores_invalid_links():
    html = """
    <html>
      <head><title>Links</title></head>
      <body>
        <a href="mailto:test@example.com">Mail</a>
        <a href="javascript:void(0)">JS</a>
        <a href="https://example.com/ok">OK</a>
      </body>
    </html>
    """

    parsed = parse_html(html, base_url="https://example.com")

    assert parsed.links == ["https://example.com/ok"]