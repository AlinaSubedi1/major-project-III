from django.contrib import admin
from .models import Movie, MovieRating, MovieReview, MovieLike, WatchHistory, UserProfile

admin.site.register(UserProfile)
admin.site.register(Movie)
admin.site.register(MovieRating)
admin.site.register(MovieReview)
admin.site.register(MovieLike)
admin.site.register(WatchHistory)
