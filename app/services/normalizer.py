"""Entity name normalization utilities."""

from __future__ import annotations

import re
from urllib.parse import urlparse

from app.models.entities import NormalizedInput


_LEGAL_SUFFIXES = {
    "limited",
    "ltd",
    "llc",
    "inc",
    "corp",
    "co",
    "company",
    "plc",
}
_NOISE_WORDS = {
    "ref",
    "invoice",
    "inv",
    "txn",
    "transaction",
    "card",
    "purchase",
    "payment",
    "debit",
    "credit",
}


def _is_noise_token(token: str) -> bool:
    if token in _NOISE_WORDS:
        return True
    if re.fullmatch(r"\d{4,}", token):
        return True
    if any(char.isdigit() for char in token) and len(token) >= 6:
        return True
    if re.fullmatch(r"[a-z]*\d+[a-z\d-]*", token):
        return True
    return False


def _normalize_website_like_input(raw: str) -> str:
    if raw.lower().startswith(("http://", "https://")):
        parsed = urlparse(raw)
        return parsed.netloc or raw
    return raw


def normalize_entity_name(raw: str) -> NormalizedInput:
    """Normalize noisy merchant text into a clean entity candidate."""

    preserved = re.sub(r"\s+", " ", raw).strip()
    website_normalized = _normalize_website_like_input(preserved)
    working = website_normalized.lower()
    working = working.replace("*", " ")
    working = re.sub(r"^www\.", "", working)
    working = re.sub(r"[^a-z0-9.\s-]", " ", working)
    working = re.sub(r"\.(co|com|org|net|io|uk|ai|app|finance|group)\b", " ", working)
    working = re.sub(r"\s+", " ", working).strip()

    tokens = [token for token in working.split() if token]
    filtered_tokens = [token for token in tokens if not _is_noise_token(token)]

    while filtered_tokens and filtered_tokens[-1] in _LEGAL_SUFFIXES:
        filtered_tokens.pop()

    if not filtered_tokens:
        filtered_tokens = [token for token in tokens if token and token not in _NOISE_WORDS]

    cleaned = " ".join(filtered_tokens).strip() or preserved
    display = " ".join(part.capitalize() for part in cleaned.split())

    return NormalizedInput(
        raw=preserved,
        cleaned=display,
        match_text=cleaned.lower(),
        tokens=cleaned.lower().split(),
    )
