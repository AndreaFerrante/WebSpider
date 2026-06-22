from spider.parser import parse

HTML = """<html><head><title> Hi </title></head>
<body>
  <script>var x = 1;</script>
  <p>Hello world</p>
  <a href="/a">A</a>
  <a href="https://other.com/b">B</a>
  <a href="mailto:x@y.com">mail</a>
  <a href="/a">duplicate</a>
</body></html>"""


def test_parse_title_and_text():
    page = parse(HTML, base_url="https://x.com/")
    assert page.title == "Hi"
    assert "Hello world" in page.text
    assert "var x" not in page.text  # script content stripped


def test_parse_links_filter_and_dedup():
    page = parse(HTML, base_url="https://x.com/")
    assert "https://x.com/a" in page.links
    assert "https://other.com/b" in page.links  # scope filtering is the crawler's job
    assert all("mailto" not in link for link in page.links)
    assert page.links.count("https://x.com/a") == 1
