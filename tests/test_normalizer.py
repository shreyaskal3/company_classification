"""Tests for merchant-text normalization."""

from app.services.normalizer import normalize_entity_name


def test_normalize_transaction_like_canva_name() -> None:
    normalized = normalize_entity_name("Canva* 04414-24908")
    assert normalized.cleaned == "Canva"
    assert normalized.match_text == "canva"


def test_normalize_transaction_like_aviva_name() -> None:
    normalized = normalize_entity_name("AVIVA LIFE BPL02LG08-021V06")
    assert normalized.cleaned == "Aviva Life"
    assert normalized.match_text == "aviva life"


def test_normalize_website_like_input() -> None:
    normalized = normalize_entity_name("WWW.IWOCA.CO.UK")
    assert normalized.cleaned == "Iwoca"
    assert normalized.match_text == "iwoca"
