from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.http import JsonResponse
from django.db.models import Q, Count, Avg
from django.views.decorators.http import require_POST, require_GET
from django.views.decorators.csrf import ensure_csrf_cookie
from django.contrib.auth.decorators import login_required

from .models import UserProfile, Movie, MovieRating, MovieReview, MovieLike, WatchHistory
from .recommender import recommend_for_user, similar_movies as similar_movies_fn

# ✅ only used if you have these forms (profile page)
from .forms import ProfileForm, UserBasicForm


# ----------------------------
# helpers
# ----------------------------
GENRE_OPTIONS = ["action", "romantic", "thriller", "comedy", "horror", "drama", "animation"]


def _parse_exclude_ids(request):
    raw = (request.GET.get("exclude") or "").strip()
    out = set()
    for part in raw.split(","):
        part = part.strip()
        if part.isdigit():
            out.add(int(part))
    return out


def _user_activity_count(user):
    likes_n = MovieLike.objects.filter(user=user).count()
    ratings_n = MovieRating.objects.filter(user=user).count()
    watches_n = WatchHistory.objects.filter(user=user).count()
    reviews_n = MovieReview.objects.filter(user=user).count()
    return likes_n + ratings_n + watches_n + reviews_n


def _movie_to_dict(m):
    return {
        "id": m.id,
        "title": m.title,
        "genres": getattr(m, "genres", "") or "",
        "poster_url": getattr(m, "poster_url", "") or "",
        "trailer_url": getattr(m, "trailer_url", "") or "",
    }


def _seed_text_for_user(request):
    """
    Genre is used ONLY at first:
      - before user opens 2 movies in recommendations
      - and before user has 2 activities
    """
    return (request.session.get("selected_genre") or "").strip().lower()


# ----------------------------
# PAGES
# ----------------------------
@ensure_csrf_cookie
def home(request):
    selected_genre = request.session.get("selected_genre") or "action"

    if request.user.is_authenticated:
        try:
            up = request.user.userprofile
            sg = getattr(up, "selected_genre", "") or ""
            if sg:
                selected_genre = sg
        except Exception:
            pass

    return render(request, "movies/home.html", {
        "genre_options": GENRE_OPTIONS,
        "selected_genre": selected_genre,
    })


def login_register_view(request):
    if request.method != "POST":
        return redirect("movies:home")

    action = (request.POST.get("action") or "").strip().lower()

    if action == "login":
        email = (request.POST.get("email") or "").strip()
        password = request.POST.get("password") or ""

        user = authenticate(request, username=email, password=password)
        if user:
            login(request, user)
            return redirect("movies:home")

        messages.error(request, "Invalid login.")
        return redirect("movies:home")

    if action == "register":
        full_name = (request.POST.get("full_name") or "").strip()
        email = (request.POST.get("email") or "").strip()
        password = request.POST.get("password") or ""
        interest = (request.POST.get("interest") or "").strip()
        age = (request.POST.get("age") or "").strip()
        address = (request.POST.get("address") or "").strip()

        if not email or not password:
            messages.error(request, "Email and password required.")
            return redirect("movies:home")

        user, created = User.objects.get_or_create(username=email, defaults={"email": email})
        if not created:
            messages.error(request, "Account already exists. Please login.")
            return redirect("movies:home")

        user.set_password(password)

        parts = full_name.split()
        if parts:
            user.first_name = parts[0]
            user.last_name = " ".join(parts[1:]) if len(parts) > 1 else ""
        user.save()

        up, _ = UserProfile.objects.get_or_create(user=user)

        # ✅ FIX: your model field is interested_movies (NOT interest)
        up.interested_movies = interest

        # safe int parse
        try:
            up.age = int(age) if str(age).strip() else None
        except Exception:
            up.age = None

        up.address = address
        up.save()

        if interest and interest.lower() in GENRE_OPTIONS:
            request.session["selected_genre"] = interest.lower()
            request.session["rec_open_count"] = 0
            request.session.modified = True

        login(request, user)
        return redirect("movies:home")

    return redirect("movies:home")


def logout_view(request):
    logout(request)
    return redirect("movies:home")


@login_required
def browse_movies(request):
    q = (request.GET.get("q") or "").strip()
    movies = Movie.objects.all()
    if q:
        movies = movies.filter(
            Q(title__icontains=q) |
            Q(genres__icontains=q) |
            Q(description__icontains=q)
        )
    movies = movies.order_by("-popularity")[:60]

    # ✅ needed by your browse.html star code
    user_ratings = dict(
        MovieRating.objects.filter(user=request.user).values_list("movie_id", "stars")
    )

    return render(request, "movies/browse.html", {
        "movies": movies,
        "q": q,
        "liked_ids": list(MovieLike.objects.filter(user=request.user).values_list("movie_id", flat=True)),
        "user_ratings": user_ratings,
    })


@login_required
def recommendations(request):
    mode = (request.GET.get("mode") or "recommended").strip().lower()
    q = (request.GET.get("q") or "").strip()

    liked_ids = list(MovieLike.objects.filter(user=request.user).values_list("movie_id", flat=True))
    rated_ids = list(MovieRating.objects.filter(user=request.user).values_list("movie_id", flat=True))
    reviewed_ids = list(MovieReview.objects.filter(user=request.user).values_list("movie_id", flat=True))
    watched_ids = list(WatchHistory.objects.filter(user=request.user).values_list("movie_id", flat=True))

    user_ratings = dict(
        MovieRating.objects.filter(user=request.user).values_list("movie_id", "stars")
    )

    title = "Recommendations"
    base = Movie.objects.all()

    def apply_search_qs(qs):
        if not q:
            return qs
        return qs.filter(
            Q(title__icontains=q) |
            Q(genres__icontains=q) |
            Q(description__icontains=q)
        )

    if mode == "recommended":
        title = "Recommendations"
        movies = recommend_for_user(
            request.user,
            top_n=4,
            engine="auto",
            seed_text=_seed_text_for_user(request)
        )
        if q:
            ql = q.lower()
            movies = [
                m for m in movies
                if (ql in (m.title or "").lower()
                    or ql in (m.genres or "").lower()
                    or ql in (m.description or "").lower())
            ]

    elif mode == "trending":
        title = "Trending"
        movies = list(apply_search_qs(base.order_by("-popularity"))[:40])

    elif mode == "history":
        title = "History"
        qs = base.filter(watched_by__user=request.user).order_by("-watched_by__id").distinct()
        movies = list(apply_search_qs(qs)[:40])

    elif mode == "liked":
        title = "Liked"
        qs = base.filter(likes__user=request.user).order_by("-likes__id").distinct()
        movies = list(apply_search_qs(qs)[:40])

    elif mode == "rated":
        title = "Rated"
        qs = base.filter(ratings__user=request.user).order_by("-ratings__id").distinct()
        movies = list(apply_search_qs(qs)[:40])

    elif mode == "reviewed":
        title = "Reviewed"
        qs = base.filter(reviews__user=request.user).order_by("-reviews__id").distinct()
        movies = list(apply_search_qs(qs)[:40])

    else:
        title = "Recommendations"
        movies = recommend_for_user(
            request.user,
            top_n=4,
            engine="auto",
            seed_text=_seed_text_for_user(request)
        )

    return render(request, "movies/recommendations.html", {
        "title": title,
        "mode": mode,
        "q": q,
        "movies": movies,
        "liked_ids": liked_ids,
        "rated_ids": rated_ids,
        "reviewed_ids": reviewed_ids,
        "watched_ids": watched_ids,
        "user_ratings": user_ratings,
    })


@login_required
def forgot_password(request):
    if request.method == "POST":
        email = (request.POST.get("email") or "").strip()
        new_password = request.POST.get("new_password") or ""
        try:
            user = User.objects.get(username=email)
            user.set_password(new_password)
            user.save()
            messages.success(request, "Password updated. Please login.")
        except User.DoesNotExist:
            messages.error(request, "No user found with that email.")
        return redirect("movies:home")
    return redirect("movies:home")


# ----------------------------
# GENRE SAVE (home page)
# ----------------------------
@login_required
@require_POST
def set_rec_genre(request):
    genre = (request.POST.get("genre") or "").strip().lower()
    if genre not in GENRE_OPTIONS:
        return JsonResponse({"ok": False, "error": "Invalid genre"}, status=400)

    request.session["selected_genre"] = genre
    request.session["rec_open_count"] = 0
    request.session.modified = True

    try:
        up, _ = UserProfile.objects.get_or_create(user=request.user)
        if hasattr(up, "selected_genre"):
            up.selected_genre = genre
            up.save()
    except Exception:
        pass

    return JsonResponse({"ok": True, "genre": genre})


# ----------------------------
# REC OPEN API
# ----------------------------
@login_required
@require_POST
def rec_open_api(request):
    c = int(request.session.get("rec_open_count") or 0)
    c += 1
    request.session["rec_open_count"] = c
    request.session.modified = True
    disable_genre = c >= 2
    return JsonResponse({"ok": True, "open_count": c, "disable_genre": disable_genre})


# ----------------------------
# RECOMMENDED API
# ----------------------------
@login_required
@require_GET
def recommended_api(request):
    exclude = _parse_exclude_ids(request)

    open_count = int(request.session.get("rec_open_count") or 0)
    activity = _user_activity_count(request.user)

    use_seed = (open_count < 2 and activity < 2)
    seed_text = _seed_text_for_user(request) if use_seed else ""

    recs = recommend_for_user(request.user, top_n=20, engine="auto", seed_text=seed_text)

    out = []
    used = set(exclude)
    for m in recs:
        if m.id in used:
            continue
        used.add(m.id)
        out.append(_movie_to_dict(m))
        if len(out) >= 12:
            break

    if not out:
        for m in Movie.objects.order_by("-popularity"):
            if m.id in used:
                continue
            out.append(_movie_to_dict(m))
            used.add(m.id)
            if len(out) >= 12:
                break

    return JsonResponse({
        "ok": True,
        "use_seed": use_seed,
        "open_count": open_count,
        "activity": activity,
        "movies": out
    })


# ----------------------------
# SIMILAR API
# ----------------------------
@login_required
@require_GET
def similar_movies_api(request, movie_id: int):
    exclude = _parse_exclude_ids(request)

    liked = set(MovieLike.objects.filter(user=request.user).values_list("movie_id", flat=True))
    rated = set(MovieRating.objects.filter(user=request.user).values_list("movie_id", flat=True))
    reviewed = set(MovieReview.objects.filter(user=request.user).values_list("movie_id", flat=True))
    watched = set(WatchHistory.objects.filter(user=request.user).values_list("movie_id", flat=True))

    exclude |= liked | rated | reviewed | watched
    exclude.add(int(movie_id))

    sims = similar_movies_fn(movie_id, top_n=15)

    out = []
    for m in sims:
        if m.id in exclude:
            continue
        out.append(_movie_to_dict(m))
        if len(out) >= 10:
            break

    if len(out) < 3:
        for m in Movie.objects.order_by("-popularity"):
            if m.id in exclude:
                continue
            out.append(_movie_to_dict(m))
            if len(out) >= 3:
                break

    return JsonResponse({"ok": True, "movies": out})


# ----------------------------
# MOVIE ACTION API (like/rate/review/watch + unrate)
# ----------------------------
@login_required
@require_POST
def movie_action_api(request):
    action = (request.POST.get("action") or "").strip().lower()
    movie_id = request.POST.get("movie_id")

    if not movie_id or not str(movie_id).isdigit():
        return JsonResponse({"ok": False, "error": "movie_id required"}, status=400)

    movie = get_object_or_404(Movie, id=int(movie_id))

    if action == "like":
        MovieLike.objects.get_or_create(user=request.user, movie=movie)
        return JsonResponse({"ok": True, "liked": True})

    if action == "unlike":
        MovieLike.objects.filter(user=request.user, movie=movie).delete()
        return JsonResponse({"ok": True, "liked": False})

    if action == "rate":
        stars = request.POST.get("stars")
        if not stars or not str(stars).isdigit():
            return JsonResponse({"ok": False, "error": "stars required"}, status=400)
        stars = max(1, min(5, int(stars)))
        MovieRating.objects.update_or_create(user=request.user, movie=movie, defaults={"stars": stars})
        return JsonResponse({"ok": True, "stars": stars})

    if action == "unrate":
        MovieRating.objects.filter(user=request.user, movie=movie).delete()
        return JsonResponse({"ok": True, "unrated": True})

    if action == "review":
        # ✅ Your model field is "text"
        text = (request.POST.get("review_text") or "").strip()
        if not text:
            return JsonResponse({"ok": False, "error": "review_text required"}, status=400)
        MovieReview.objects.update_or_create(user=request.user, movie=movie, defaults={"text": text})
        return JsonResponse({"ok": True, "sentiment": "✅ Saved"})

    if action == "watch":
        WatchHistory.objects.update_or_create(user=request.user, movie=movie)
        return JsonResponse({"ok": True})

    return JsonResponse({"ok": False, "error": "Invalid action"}, status=400)


# ----------------------------
# PERSONALIZATION HELPERS (KEEP)
# ----------------------------
def _genre_tokens(genres_text: str):
    if not genres_text:
        return []
    parts = []
    for x in genres_text.replace("|", ",").replace("/", ",").split(","):
        x = x.strip().lower()
        if x:
            parts.append(x)
    return parts


def _user_top_genres(user, top_k=2):
    liked_ids = list(MovieLike.objects.filter(user=user).values_list("movie_id", flat=True))
    rated_ids = list(MovieRating.objects.filter(user=user).values_list("movie_id", flat=True))
    watched_ids = list(WatchHistory.objects.filter(user=user).values_list("movie_id", flat=True))

    ids = set(liked_ids + rated_ids + watched_ids)
    if not ids:
        # fallback to profile interested_movies
        try:
            up = user.userprofile
            if getattr(up, "interested_movies", ""):
                return _genre_tokens(up.interested_movies)[:top_k]
        except Exception:
            return []
        return []

    counts = {}
    for m in Movie.objects.filter(id__in=list(ids)).only("genres"):
        for g in _genre_tokens(m.genres):
            counts[g] = counts.get(g, 0) + 1

    ranked = sorted(counts.items(), key=lambda x: x[1], reverse=True)
    return [g for g, _ in ranked[:top_k]]


# ----------------------------
# PROFILE SETTINGS (KEEP)
# ----------------------------
# @login_required
# def profile_settings(request):
#     up, _ = UserProfile.objects.get_or_create(user=request.user)

#     if request.method == "POST":
#         uform = UserBasicForm(request.POST, instance=request.user)
#         pform = ProfileForm(request.POST, request.FILES, instance=up)

#         if uform.is_valid() and pform.is_valid():
#             uform.save()
#             pform.save()
#             messages.success(request, "Profile updated.")
#             return redirect("movies:profile_settings")
#         else:
#             messages.error(request, "Please fix the errors below.")
#     else:
#         uform = UserBasicForm(instance=request.user)
#         pform = ProfileForm(instance=up)

#     return render(request, "movies/profile_settings.html", {
#         "uform": uform,
#         "pform": pform,
#         "profile": up
#     })
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth import update_session_auth_hash

@login_required
def profile_settings(request):
    up, _ = UserProfile.objects.get_or_create(user=request.user)

    # forms
    uform = UserBasicForm(instance=request.user)
    pform = ProfileForm(instance=up)
    pass_form = PasswordChangeForm(user=request.user)

    if request.method == "POST":
        action = (request.POST.get("action") or "").strip()

        # ✅ update profile
        if action == "update_profile":
            uform = UserBasicForm(request.POST, instance=request.user)
            pform = ProfileForm(request.POST, request.FILES, instance=up)

            if uform.is_valid() and pform.is_valid():
                uform.save()
                pform.save()
                messages.success(request, "Profile updated.")
                return redirect("movies:profile_settings")
            else:
                messages.error(request, "Please fix the errors below.")

        # ✅ change password (same page)
        elif action == "change_password":
            pass_form = PasswordChangeForm(user=request.user, data=request.POST)
            if pass_form.is_valid():
                user = pass_form.save()
                # keep user logged in after password change
                update_session_auth_hash(request, user)
                messages.success(request, "Password updated successfully.")
                return redirect("movies:profile_settings")
            else:
                messages.error(request, "Please fix the password errors below.")

    return render(request, "movies/profile_settings.html", {
        "uform": uform,
        "pform": pform,
        "pass_form": pass_form,
        "profile": up
    })


# ----------------------------
# DISCOVER API (KEEP ADVANCED)
# ----------------------------
@login_required
@require_GET
def discover_api(request):
    sort = (request.GET.get("sort") or "for_you").strip().lower()
    limit = int(request.GET.get("limit") or 20)

    qs = Movie.objects.all()

    if sort == "top_rated":
        qs = qs.annotate(avg_user_rating=Avg("ratings__stars"), nratings=Count("ratings")) \
               .order_by("-avg_user_rating", "-nratings", "-popularity")

    elif sort == "most_watched":
        qs = qs.annotate(nwatch=Count("watched_by")) \
               .order_by("-nwatch", "-popularity")

    else:
        top_genres = _user_top_genres(request.user, top_k=2)
        if top_genres:
            genre_q = Q()
            for g in top_genres:
                genre_q |= Q(genres__icontains=g)
            qs = qs.filter(genre_q)
        qs = qs.order_by("-popularity")

    movies = list(qs[:limit])

    return JsonResponse({
        "ok": True,
        "sort": sort,
        "movies": [_movie_to_dict(m) for m in movies]
    })