from django.contrib.auth.decorators import user_passes_test
from django.shortcuts import render
from django.contrib.auth.models import User
from movies.models import MovieLike, MovieReview

def staff_required(view_func):
    return user_passes_test(lambda u: u.is_authenticated and (u.is_staff or u.is_superuser))(view_func)

@staff_required
def engagement_page(request):
    likes = MovieLike.objects.select_related("user", "movie").order_by("-id")[:400]
    reviews = MovieReview.objects.select_related("user", "movie").order_by("-id")[:400]
    logins = User.objects.exclude(last_login__isnull=True).order_by("-last_login")[:400]
    new_users = User.objects.all().order_by("-date_joined")[:400]

    return render(request, "dashboard/engagement/engagement.html", {
        "likes": likes,
        "reviews": reviews,
        "logins": logins,
        "new_users": new_users,
    })