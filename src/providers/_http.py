import httpx

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)

HTML_HEADERS = {
    "User-Agent": UA,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

_shared_client: httpx.AsyncClient | None = None


def get_client() -> httpx.AsyncClient:
    global _shared_client
    if _shared_client is None or _shared_client.is_closed:
        _shared_client = httpx.AsyncClient(
            timeout=httpx.Timeout(15.0, connect=5.0),
            follow_redirects=True,
            limits=httpx.Limits(max_connections=100, max_keepalive_connections=20),
        )
    return _shared_client


async def close_client() -> None:
    global _shared_client
    if _shared_client is not None and not _shared_client.is_closed:
        await _shared_client.aclose()
    _shared_client = None


async def fetch_text(url: str, headers: dict | None = None, timeout: float = 15.0) -> str:
    h = dict(HTML_HEADERS)
    if headers:
        h.update(headers)
    client = get_client()
    res = await client.get(url, headers=h, timeout=timeout)
    if res.status_code != 200:
        raise RuntimeError(f"HTTP {res.status_code} fetching {url}")
    return res.text


async def fetch_json(url: str, headers: dict | None = None, timeout: float = 15.0):
    h = {"User-Agent": UA, "Accept": "application/json"}
    if headers:
        h.update(headers)
    client = get_client()
    res = await client.get(url, headers=h, timeout=timeout)
    if res.status_code != 200:
        raise RuntimeError(f"HTTP {res.status_code} fetching {url}")
    return res.json()
