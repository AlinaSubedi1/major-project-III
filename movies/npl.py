import re

POSITIVE = [
    "ramro", "ramrai", "dammi", "dami", "ekdam ramro", "best", "nice", "good",
    "awesome", "excellent", "super", "love", "liked", "majja", "majako"
]
NEGATIVE = [
    "naramo", "narai", "bekar", "bakwas", "boring", "bad", "waste",
    "not good", "worst", "ghatiya", "manparena"
]

def normalize_text(t: str) -> str:
    t = (t or "").lower().strip()
    t = re.sub(r"\s+", " ", t)
    return t

def sentiment_label(text: str) -> str:
    t = normalize_text(text)

    # quick phrase match
    for p in POSITIVE:
        if p in t:
            return "positive"
    for n in NEGATIVE:
        if n in t:
            return "negative"

    return "neutral"

def sentiment_human(label: str) -> str:
    return {"positive": "Good review", "negative": "Bad review", "neutral": "Neutral"}.get(label, "Neutral")
