from django.contrib.auth.decorators import user_passes_test
from django.shortcuts import render
from django.contrib.auth.models import User

def staff_required(view_func):
    return user_passes_test(
        lambda u: u.is_authenticated and (u.is_staff or u.is_superuser),
        login_url="/panel/login/"
    )(view_func)

@staff_required
def users_list(request):
    users = User.objects.all().order_by("-date_joined")

    return render(request, "dashboard/users/list.html", {
        "users": users
    })