from textblob import TextBlob

def sentiment_label(text: str) -> str:
    """
    Uses NLP (TextBlob) to detect sentiment.
    Returns: 'positive', 'negative', or 'neutral'
    """
    if not text:
        return "neutral"

    polarity = TextBlob(text).sentiment.polarity

    if polarity > 0.1:
        return "positive"
    elif polarity < -0.1:
        return "negative"
    return "neutral"


def sentiment_human(label: str) -> str:
    return {
        "positive": "Good review",
        "negative": "Bad review",
        "neutral": "Neutral"
    }.get(label, "Neutral")
