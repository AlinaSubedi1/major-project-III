from django.urls import path
from .views.auth import admin_login, admin_logout
from .views.dashboard import home
from .views.movies import movies_list
from .views.users import users_list
from .views.engagement import engagement_page

app_name = "dashboard"

urlpatterns = [
    path("login/", admin_login, name="login"),
    path("logout/", admin_logout, name="logout"),

    path("", home, name="home"),
    path("movies/", movies_list, name="movies"),
    path("users/", users_list, name="users"),
    path("engagement/", engagement_page, name="engagement"),
]