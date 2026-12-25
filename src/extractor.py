import asyncio
from fastapi import HTTPException
from src.config import ANILIST_URL, iter_miruro_pipe_targets
from src.parser import encode_pipe_request, decode_pipe_response, deep_translate
from src.providers._http import get_client


async def anilist_query(query: str, variables: dict = None):
    body = {"query": query}
    if variables:
        body["variables"] = variables

    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36",
        "Origin": "https://www.miruro.ru",
        "Referer": "https://www.miruro.ru/",
    }

    client = get_client()
    res = await client.post(ANILIST_URL, json=body, headers=headers, timeout=15.0)
    if res.status_code != 200:
        raise HTTPException(status_code=500, detail="anilist query failed")
    return res.json().get("data", {})


async def _pipe_get_one(pipe_target: str, headers: dict, timeout: float = 5.0):
    client = get_client()
    res = await client.get(pipe_target, headers=headers, timeout=timeout)
    if res.status_code == 200:
        return res.status_code, res.text.strip()
    return res.status_code, None


async def fetch_pipe_parallel(encoded_req: str, timeout: float = 5.0) -> str:
    """Race all MIRURO_BASE_URLS mirrors in parallel and return the first 200 body."""
    pending = {
        asyncio.ensure_future(_pipe_get_one(url, headers, timeout=timeout))
        for url, headers in iter_miruro_pipe_targets(encoded_req)
    }
    last_status = None
    try:
        while pending:
            done, pending = await asyncio.wait(pending, return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                try:
                    status, text = task.result()
                    last_status = status
                    if status == 200 and text is not None:
                        return text
                except Exception as e:
                    print(f"[KUHI API] Miruro pipe mirror failed: {e}")
    finally:
        for task in pending:
            task.cancel()
    raise HTTPException(status_code=last_status or 502, detail="pipe request failed")


async def fetch_raw_episodes(anilist_id: int) -> dict:
    payload = {
        "path": "episodes",
        "method": "GET",
        "query": {"anilistId": anilist_id},
        "body": None,
        "version": "0.1.0",
    }
    encoded_req = encode_pipe_request(payload)
    raw_text = await fetch_pipe_parallel(encoded_req, timeout=5.0)
    data = decode_pipe_response(raw_text)
    deep_translate(data)
    return data
