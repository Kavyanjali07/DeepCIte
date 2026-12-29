import httpx
import pytest

from app.safe_fetch import MAX_BYTES, BlockedUrl, FetchError, check_url, extract_text, fetch_page, is_public

PUBLIC = "93.184.216.34"


def resolver(table=None):
    async def lookup(host, port):
        return (table or {}).get(host, [PUBLIC])

    return lookup


def reply(status=200, body=b"hello", **headers):
    return httpx.Response(status, content=body, headers={"content-type": "text/html", **headers})


@pytest.mark.parametrize(
    "address",
    ["127.0.0.1", "10.0.0.5", "172.16.0.1", "192.168.1.1", "169.254.169.254", "0.0.0.0", "100.64.0.1",
     "::1", "fe80::1", "fc00::1", "::ffff:127.0.0.1", "64:ff9b::a9fe:a9fe", "2002:7f00:1::", "224.0.0.1", "junk"],
)  # fmt: skip
def test_private_addresses_are_rejected(address):
    assert not is_public(address)


@pytest.mark.parametrize("address", [PUBLIC, "2606:4700:4700::1111", "::ffff:8.8.8.8"])
def test_public_addresses_are_allowed(address):
    assert is_public(address)


@pytest.mark.parametrize(
    "url",
    ["file:///etc/passwd", "ftp://example.com/", "http://example.com:8080/", "http://user:pw@example.com/",
     "http://", "not a url", "http://example.com:99999/"],
)  # fmt: skip
async def test_bad_urls_are_blocked(url):
    with pytest.raises(BlockedUrl):
        await check_url(url, resolver())


@pytest.mark.parametrize("url", ["http://127.0.0.1/", "http://localhost/", "http://[::1]/", "http://2130706433/"])
async def test_local_urls_are_blocked_with_real_resolution(url):
    with pytest.raises(FetchError):
        await check_url(url)


async def test_one_private_answer_blocks_the_host():
    with pytest.raises(BlockedUrl):
        await check_url("https://mixed.test/", resolver({"mixed.test": [PUBLIC, "10.0.0.1"]}))


async def test_connects_to_the_checked_ip_and_keeps_the_host_name():
    seen = []

    def handler(request):
        seen.append(request)
        return reply(body=b"<title>T</title><p>Body text</p>")

    page = await fetch_page("https://news.test/a?b=1", resolver=resolver(), transport=httpx.MockTransport(handler))
    assert seen[0].url.host == PUBLIC
    assert seen[0].url.raw_path == b"/a?b=1"
    assert seen[0].headers["host"] == "news.test"
    assert seen[0].extensions["sni_hostname"] == "news.test"
    assert (page.title, page.text) == ("T", "T\nBody text") or page.text.endswith("Body text")


async def test_redirect_to_private_address_is_blocked():
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(302, headers={"location": "http://internal.test/admin"})

    with pytest.raises(BlockedUrl):
        await fetch_page(
            "https://news.test/",
            resolver=resolver({"internal.test": ["192.168.0.10"]}),
            transport=httpx.MockTransport(handler),
        )
    assert len(calls) == 1


async def test_redirects_are_limited():
    transport = httpx.MockTransport(lambda r: httpx.Response(302, headers={"location": "/again"}))
    with pytest.raises(FetchError, match="redirects"):
        await fetch_page("https://news.test/", resolver=resolver(), transport=transport)


@pytest.mark.parametrize(
    "response",
    [reply(404), reply(500), reply(**{"content-type": "application/pdf"}), reply(body=b"x" * (MAX_BYTES + 1))],
)
async def test_unusable_pages_are_rejected(response):
    with pytest.raises(FetchError):
        await fetch_page("https://news.test/", resolver=resolver(), transport=httpx.MockTransport(lambda r: response))


def test_text_extraction_keeps_words_whole_and_drops_page_furniture():
    html = "<body><nav>Menu</nav><p>The <b>GI</b>L is a lock.</p><p>Next</p><script>x()</script></body>"
    text = extract_text(html, "text/html")[1]
    assert "The GIL is a lock." in text
    assert "lock.Next" not in text
    assert "Menu" not in text and "x()" not in text
