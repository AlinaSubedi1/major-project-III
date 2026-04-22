from django.urls import path
from . import views

app_name = "movies"

urlpatterns = [
    # pages
    path("", views.home, name="home"),
    path("auth/", views.login_register_view, name="login_register"),
    path("logout/", views.logout_view, name="logout"),
    path("browse/", views.browse_movies, name="browse"),
    path("recommendations/", views.recommendations, name="recommendations"),
    path("forgot-password/", views.forgot_password, name="forgot_password"),

    # genre save (home dropdown)
    path("set-genre/", views.set_rec_genre, name="set_genre"),

    # APIs
    path("api/action/", views.movie_action_api, name="movie_action_api"),
    path("api/recommended/", views.recommended_api, name="recommended_api"),
    path("api/similar/<int:movie_id>/", views.similar_movies_api, name="similar_movies_api"),
    path("api/rec-open/", views.rec_open_api, name="rec_open_api"),

    path("profile/", views.profile_settings, name="profile_settings"),
    path("api/discover/", views.discover_api, name="discover_api"),
    
      
]