from spider.urls import in_scope, is_probably_html, normalize


def test_normalize_strips_fragment_and_default_port():
    assert normalize("https://Example.com:443/path#frag") == "https://example.com/path"


def test_normalize_resolves_relative():
    assert normalize("about", base="https://x.com/dir/page") == "https://x.com/dir/about"


def test_normalize_rejects_mailto():
    assert normalize("mailto:a@b.com") is None


def test_normalize_gives_empty_path_a_slash():
    assert normalize("https://x.com") == "https://x.com/"


def test_in_scope_subdomain():
    assert in_scope("https://blog.x.com/a", "www.x.com", include_subdomains=True)
    assert in_scope("https://x.com/a", "x.com", include_subdomains=True)


def test_in_scope_rejects_lookalike_domain():
    assert not in_scope("https://notx.com/a", "x.com", include_subdomains=True)


def test_in_scope_regression_for_lstrip_bug():
    # 'web.com' must not be mangled into 'eb.com' by faulty www-stripping.
    assert in_scope("https://web.com/a", "web.com", include_subdomains=False)


def test_in_scope_exact_host_only():
    assert not in_scope("https://blog.x.com/a", "x.com", include_subdomains=False)


def test_is_probably_html():
    assert is_probably_html("https://x.com/page")
    assert not is_probably_html("https://x.com/file.pdf")
