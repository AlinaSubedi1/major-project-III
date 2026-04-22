from django.core.management.base import BaseCommand
from movies.models import Movie
from movies.tmdb import fetch_popular_movies, fetch_movie_details, get_trailer_embed_url, IMG_BASE

class Command(BaseCommand):
    help = "Sync popular movies from TMDB into local DB"

    def add_arguments(self, parser):
        parser.add_argument("--pages", type=int, default=2)

    def handle(self, *args, **opts):
        pages = opts["pages"]
        items = fetch_popular_movies(pages=pages)

        count = 0
        for it in items:
            tmdb_id = it.get("id")
            if not tmdb_id:
                continue

            details = fetch_movie_details(tmdb_id)

            title = details.get("title") or it.get("title") or ""
            overview = details.get("overview") or ""
            popularity = float(details.get("popularity") or it.get("popularity") or 0)

            poster_path = details.get("poster_path") or it.get("poster_path")
            poster_url = f"{IMG_BASE}{poster_path}" if poster_path else None

            genres_list = details.get("genres", [])
            genres = ", ".join([g["name"] for g in genres_list]) if genres_list else ""

            trailer_url = get_trailer_embed_url(tmdb_id)

            Movie.objects.update_or_create(
                tmdb_id=tmdb_id,
                defaults={
                    "title": title,
                    "description": overview,
                    "poster_url": poster_url,
                    "genres": genres,
                    "trailer_url": trailer_url,
                    "popularity": popularity,
                }
            )
            count += 1

        self.stdout.write(self.style.SUCCESS(f"Synced {count} movies."))
