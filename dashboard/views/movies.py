from django.contrib.auth.decorators import user_passes_test
from django.shortcuts import render
from movies.models import Movie

def staff_required(view_func):
    return user_passes_test(
        lambda u: u.is_authenticated and (u.is_staff or u.is_superuser),
        login_url="/panel/login/"
    )(view_func)

@staff_required
def movies_list(request):
    movies = Movie.objects.all().order_by("-id")  # latest first
    return render(request, "dashboard/movies/list.html", {"movies": movies})