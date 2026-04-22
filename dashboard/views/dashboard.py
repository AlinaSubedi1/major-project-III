from django.contrib.auth.decorators import user_passes_test
from django.shortcuts import render
from django.contrib.auth.models import User
from movies.models import Movie, MovieLike, MovieReview

def staff_required(view_func):
    return user_passes_test(lambda u: u.is_authenticated and (u.is_staff or u.is_superuser))(view_func)

@staff_required
def home(request):
    context = {
        "total_users": User.objects.count(),
        "total_movies": Movie.objects.count(),
        "total_likes": MovieLike.objects.count(),
        "total_reviews": MovieReview.objects.count(),
    }
    return render(request, "dashboard/dashboard.html", context)