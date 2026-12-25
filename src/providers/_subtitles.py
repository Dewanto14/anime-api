import os

from src.providers._http import get_client

WYZIE_SEARCH_URL = "https://sub.wyzie.io/search"
WYZIE_TIMEOUT = 5.0


def _extract_external_id(media_ctx: dict | None) -> tuple[str | None, bool, int]:
    """Return (external_id, is_movie, season) from ARM or Ani.zip mappings."""
    if not isinstance(media_ctx, dict):
        return None, False, 1

    media = media_ctx.get("media") or {}
    arm = media.get("arm") or {}
    anizip = media_ctx.get("anizip") or {}
    mappings = anizip.get("mappings") if isinstance(anizip, dict) else {}
    if not isinstance(mappings, dict):
        mappings = {}

    is_movie = (media.get("format") or "").upper() == "MOVIE"

    tmdb_id = arm.get("themoviedb") or mappings.get("themoviedb_id")
    imdb_id = arm.get("imdb") or mappings.get("imdb_id")

    ext_id = None
    if tmdb_id:
        ext_id = str(tmdb_id)
    elif imdb_id:
        ext_id = str(imdb_id)

    season = 1
    return ext_id, is_movie, season


async def fetch_wyzie_subtitles(media_ctx: dict | None, episode: int = 1) -> list[dict]:
    """Fetch subtitles from Wyzie Subs safely. Returns [] on any error."""
    try:
        ext_id, is_movie, season = _extract_external_id(media_ctx)
        if not ext_id:
            return []

        params: dict[str, str | int] = {"id": ext_id}
        if not is_movie:
            params["season"] = season
            params["episode"] = episode

        api_key = os.getenv("WYZIE_API_KEY", "").strip()
        if api_key:
            params["key"] = api_key

        client = get_client()
        res = await client.get(WYZIE_SEARCH_URL, params=params, timeout=WYZIE_TIMEOUT)
        if res.status_code != 200:
            return []

        payload = res.json()
        if not isinstance(payload, list):
            return []

        out: list[dict] = []
        for item in payload:
            if not isinstance(item, dict):
                continue
            url = item.get("url")
            if not url:
                continue
            out.append({
                "url": url,
                "label": item.get("display") or item.get("language") or "Unknown",
                "lang": item.get("language", ""),
                "source": "wyzie",
                "format": item.get("format", "srt"),
            })
        return out
    except Exception:
        return []
