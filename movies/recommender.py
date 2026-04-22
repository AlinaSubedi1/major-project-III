from collections import defaultdict
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from .models import Movie, MovieRating, MovieLike, WatchHistory


# ----------------------------
# CONTENT-BASED (TF-IDF)
# seed_text lets us “warm start” using genre/interest at first.
# ----------------------------
def _content_based(user, top_n=8, seed_text=""):
    movies = list(Movie.objects.all())
    if not movies:
        return []

    texts = [f"{m.title} {m.genres} {m.description}" for m in movies]
    vectorizer = TfidfVectorizer(stop_words="english", max_features=5000)
    X = vectorizer.fit_transform(texts)

    interest_text = ""
    try:
        # you may store interest in different fields; keep both safe
        up = user.userprofile
        interest_text = (getattr(up, "interested_movies", "") or "")
        # if you have "interest" field (like action/comedy) include it too
        interest_text += " " + (getattr(up, "interest", "") or "")
    except Exception:
        interest_text = ""

    liked_ids = set(MovieLike.objects.filter(user=user).values_list("movie_id", flat=True))
    high_rated_ids = set(MovieRating.objects.filter(user=user, stars__gte=4).values_list("movie_id", flat=True))

    pref_parts = [seed_text or "", interest_text]
    for m in movies:
        if m.id in liked_ids or m.id in high_rated_ids:
            pref_parts.append(f"{m.title} {m.genres} {m.description}")

    pref_text = " ".join([p for p in pref_parts if p]).strip()

    # no preference => trending fallback
    if not pref_text:
        return list(Movie.objects.order_by("-popularity")[:top_n])

    user_vec = vectorizer.transform([pref_text])
    sims = cosine_similarity(user_vec, X).flatten()

    scored = list(zip(movies, sims))
    scored.sort(key=lambda t: t[1], reverse=True)

    results = []
    used = set()

    for m, _ in scored:
        if m.id in used:
            continue
        used.add(m.id)

        # avoid recommending already-liked/high-rated
        if m.id in liked_ids or m.id in high_rated_ids:
            continue

        results.append(m)
        if len(results) >= top_n:
            break

    # fill if needed
    if len(results) < top_n:
        for m in Movie.objects.order_by("-popularity"):
            if m.id not in used and m.id not in liked_ids and m.id not in high_rated_ids:
                results.append(m)
                if len(results) >= top_n:
                    break

    return results[:top_n]


# ----------------------------
# COLLABORATIVE FILTERING (User-based cosine)
# implicit feedback: like=2, watch=1, rating(stars/5)
# ----------------------------
def _collaborative(user, top_n=8):
    scores = defaultdict(lambda: defaultdict(float))

    for row in MovieLike.objects.all().values("user_id", "movie_id"):
        scores[row["user_id"]][row["movie_id"]] += 2.0

    for row in WatchHistory.objects.all().values("user_id", "movie_id"):
        scores[row["user_id"]][row["movie_id"]] += 1.0

    for row in MovieRating.objects.all().values("user_id", "movie_id", "stars"):
        scores[row["user_id"]][row["movie_id"]] += (float(row["stars"]) / 5.0)

    uid = user.id
    if uid not in scores or len(scores[uid]) == 0:
        return []

    # need at least 2 users with data for user-based CF
    if len(scores.keys()) < 2:
        return []

    all_movie_ids = list(Movie.objects.values_list("id", flat=True))
    if not all_movie_ids:
        return []

    def to_vec(u):
        m = scores.get(u, {})
        return [m.get(mid, 0.0) for mid in all_movie_ids]

    target_vec = to_vec(uid)

    sims = []
    for other_uid in scores.keys():
        if other_uid == uid:
            continue
        other_vec = to_vec(other_uid)
        sim = cosine_similarity([target_vec], [other_vec])[0][0]
        if sim > 0:
            sims.append((other_uid, sim))

    if not sims:
        return []

    sims.sort(key=lambda x: x[1], reverse=True)
    top_neighbors = sims[:15]

    seen = set(scores[uid].keys())
    pred = defaultdict(float)

    for other_uid, sim in top_neighbors:
        for mid, w in scores[other_uid].items():
            if mid in seen:
                continue
            pred[mid] += sim * w

    if not pred:
        return []

    ranked_movie_ids = sorted(pred.items(), key=lambda x: x[1], reverse=True)
    ranked_movie_ids = [mid for mid, _ in ranked_movie_ids[:top_n * 3]]

    movies_map = {m.id: m for m in Movie.objects.filter(id__in=ranked_movie_ids)}
    results = [movies_map[mid] for mid in ranked_movie_ids if mid in movies_map]

    if len(results) < top_n:
        used = {m.id for m in results} | seen
        for m in Movie.objects.order_by("-popularity"):
            if m.id not in used:
                results.append(m)
                if len(results) >= top_n:
                    break

    return results[:top_n]


def _activity_count(user):
    likes_n = MovieLike.objects.filter(user=user).count()
    ratings_n = MovieRating.objects.filter(user=user).count()
    watches_n = WatchHistory.objects.filter(user=user).count()
    return likes_n + ratings_n + watches_n


# ----------------------------
# PUBLIC API
# AUTO:
# - activity < 2 => content-based (seeded by genre/interest)
# - activity >= 2 => collaborative first, fallback to content
# ----------------------------
def recommend_for_user(user, top_n=8, engine="auto", seed_text=""):
    if not user or not getattr(user, "is_authenticated", False):
        return list(Movie.objects.order_by("-popularity")[:top_n])

    engine = (engine or "auto").lower().strip()

    if engine == "content":
        return _content_based(user, top_n=top_n, seed_text=seed_text)

    if engine == "collab":
        cf = _collaborative(user, top_n=top_n)
        return cf if cf else _content_based(user, top_n=top_n, seed_text=seed_text)

    # AUTO:
    activity = _activity_count(user)

    if activity < 2:
        return _content_based(user, top_n=top_n, seed_text=seed_text)

    cf = _collaborative(user, top_n=top_n)
    if cf:
        return cf

    return _content_based(user, top_n=top_n, seed_text=seed_text)


# ----------------------------
# SIMILAR MOVIES (content similarity)
# ----------------------------
def similar_movies(movie_id: int, top_n: int = 3):
    movies = list(Movie.objects.all())
    if not movies:
        return []

    target_index = None
    for i, m in enumerate(movies):
        if m.id == movie_id:
            target_index = i
            break

    if target_index is None:
        return []

    texts = [f"{m.title} {m.genres} {m.description}" for m in movies]
    vectorizer = TfidfVectorizer(stop_words="english", max_features=5000)
    X = vectorizer.fit_transform(texts)

    sims = cosine_similarity(X[target_index], X).flatten()
    scored = list(zip(movies, sims))
    scored.sort(key=lambda t: t[1], reverse=True)

    results = []
    used = {movie_id}

    for m, _ in scored:
        if m.id in used:
            continue
        used.add(m.id)
        results.append(m)
        if len(results) >= top_n:
            break

    if len(results) < top_n:
        for m in Movie.objects.order_by("-popularity"):
            if m.id not in used:
                results.append(m)
                if len(results) >= top_n:
                    break

    return results[:top_n]