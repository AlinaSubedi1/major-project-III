import requests
from django.conf import settings

TMDB_BASE = "https://api.themoviedb.org/3"
IMG_BASE = "https://image.tmdb.org/t/p/w500"

def tmdb_get(path, params=None):
    params = params or {}
    params.update({
        "api_key": settings.TMDB_API_KEY,
        "language": getattr(settings, "TMDB_LANGUAGE", "en-US"),
    })
    r = requests.get(f"{TMDB_BASE}{path}", params=params, timeout=20)
    r.raise_for_status()
    return r.json()

def fetch_popular_movies(pages=2):
    all_items = []
    for page in range(1, pages + 1):
        data = tmdb_get("/movie/popular", params={"page": page})
        all_items.extend(data.get("results", []))
    return all_items

def fetch_movie_details(tmdb_id: int):
    return tmdb_get(f"/movie/{tmdb_id}")

def get_trailer_embed_url(tmdb_id: int):
    data = tmdb_get(f"/movie/{tmdb_id}/videos")
    results = data.get("results", []) or []

    # Prefer official trailers first
    preferred = []
    fallback = []

    for v in results:
        if v.get("site") != "YouTube":
            continue
        key = v.get("key")
        if not key:
            continue

        vtype = (v.get("type") or "").lower()      # Trailer / Teaser / Clip
        official = bool(v.get("official"))

        # Strong preference: official trailers
        if vtype == "trailer" and official:
            preferred.append(key)
        elif vtype == "trailer":
            fallback.append(key)

    key = preferred[0] if preferred else (fallback[0] if fallback else None)
    if not key:
        return None

    # Use the nocookie domain + correct params
    return f"https://www.youtube-nocookie.com/embed/{key}?rel=0"
