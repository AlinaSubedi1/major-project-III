from django.db import models
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator, MaxValueValidator


class UserProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    address = models.CharField(max_length=255, blank=True, null=True)
    interested_movies = models.CharField(max_length=255, blank=True, null=True)
    age = models.IntegerField(blank=True, null=True)

    # ✅ ADD HERE (profile photo)
    photo = models.ImageField(upload_to="profiles/", blank=True, null=True)

    # ✅ OPTIONAL (you are using selected_genre in session)
    selected_genre = models.CharField(max_length=32, blank=True, default="")

    def __str__(self):
        return self.user.first_name or self.user.username


class Movie(models.Model):
    tmdb_id = models.IntegerField(unique=True)
    title = models.CharField(max_length=255)
    poster_url = models.URLField(blank=True, null=True)
    description = models.TextField(blank=True)
    genres = models.CharField(max_length=255, blank=True)
    trailer_url = models.URLField(blank=True, null=True)   # YouTube embed URL preferred
    popularity = models.FloatField(default=0)

    def __str__(self):
        return self.title

    @property
    def avg_rating(self):
        qs = self.ratings.all()
        if not qs.exists():
            return 0
        return round(sum(r.stars for r in qs) / qs.count(), 1)


class MovieRating(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    movie = models.ForeignKey(Movie, related_name="ratings", on_delete=models.CASCADE)
    stars = models.IntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("user", "movie")

    def __str__(self):
        return f"{self.user.username} rated {self.movie.title} {self.stars}★"


class MovieReview(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    movie = models.ForeignKey(Movie, related_name="reviews", on_delete=models.CASCADE)
    text = models.TextField()

    sentiment_label = models.CharField(
        max_length=20,
        blank=True,
        default="neutral"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Review by {self.user.username} on {self.movie.title}"


class MovieLike(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    movie = models.ForeignKey(Movie, related_name="likes", on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("user", "movie")

    def __str__(self):
        return f"{self.user.username} liked {self.movie.title}"


class WatchHistory(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    movie = models.ForeignKey(Movie, related_name="watched_by", on_delete=models.CASCADE)
    watched_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-watched_at"]
        unique_together = ("user", "movie")

    def __str__(self):
        return f"{self.user.username} watched {self.movie.title}"