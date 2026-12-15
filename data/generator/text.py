"""Text helpers: matching labels across sources, ASCII slugs for e-mail addresses."""
import re
import unicodedata

STOPWORDS = {"de", "des", "du", "la", "le", "les", "et", "en", "a", "au", "aux", "l", "d", "parcours", "mention",
             "licence", "master", "specialite", "formation", "initiale", "ou", "pour", "par", "sur"}


def ascii_lower(text: str) -> str:
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()


def tokens(text: str) -> set[str]:
    return {w for w in re.split(r"[^a-z0-9]+", ascii_lower(text)) if len(w) > 2 and w not in STOPWORDS}


def similarity(a: str, b: str) -> float:
    """Jaccard index of the significant words of two labels."""
    ta, tb = tokens(a), tokens(b)
    return len(ta & tb) / len(ta | tb) if ta and tb else 0.0


def slug(text: str) -> str:
    return re.sub(r"[^a-z]+", "", ascii_lower(text))
