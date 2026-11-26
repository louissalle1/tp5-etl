"""TRANSFORM — validation ligne à ligne, nettoyage, enrichissement, dédoublonnage.

Principe : une ligne invalide n'arrête pas le pipeline ; elle part en QUARANTAINE avec sa raison.
"""
from __future__ import annotations

import html
import re
import time
from datetime import datetime, timezone

REJECT_REASONS = ["parent_asin_manquant", "user_id_manquant", "rating_hors_bornes", "timestamp_invalide",
                  "date_hors_periode", "texte_sans_lettres", "texte_trop_court", "doublon"]

TAG_RE = re.compile(r"<[^>]+>")
SPACE_RE = re.compile(r"\s+")
MIN_TS = 788_918_400_000  # 1995-01-01 00:00 UTC en ms (Amazon n'existait pas avant)


def clean_text(text: str | None) -> str:
    if not text:
        return ""
    return SPACE_RE.sub(" ", html.unescape(TAG_RE.sub(" ", text))).strip()


def validate(row: dict, min_chars: int) -> str | None:
    """Renvoie None si la ligne est valide, sinon la raison du rejet."""
    if not row.get("parent_asin"):
        return "parent_asin_manquant"
    if not row.get("user_id"):
        return "user_id_manquant"
    r = row.get("rating")
    if r is None or not 1 <= r <= 5:
        return "rating_hors_bornes"
    ts = row.get("timestamp")
    if not isinstance(ts, int) or ts <= 0:
        return "timestamp_invalide"
    if ts < MIN_TS or ts > time.time() * 1000:          # NOUVELLE RÈGLE 1
        return "date_hors_periode"
    text = clean_text(row.get("text"))
    if not any(c.isalpha() for c in text):              # NOUVELLE RÈGLE 2 (avant la longueur : raison plus précise)
        return "texte_sans_lettres"
    if len(text) < min_chars:
        return "texte_trop_court"
    return None


def enrich(row: dict) -> dict:
    text = clean_text(row["text"])
    dt = datetime.fromtimestamp(row["timestamp"] / 1000, tz=timezone.utc)
    return {
        "parent_asin": row["parent_asin"],
        "user_id": row["user_id"],
        "rating": float(row["rating"]),
        "title": clean_text(row.get("title")),
        "text": text,
        "n_words": len(text.split()),
        "n_exclamations": text.count("!"),  # NOUVELLE FEATURE
        "review_date": dt.date().isoformat(),
        "year": dt.year,
        "helpful_vote": int(row.get("helpful_vote") or 0),
        "verified_purchase": bool(row.get("verified_purchase")),
        "label": "neg" if row["rating"] <= 2 else ("neu" if row["rating"] == 3 else "pos"),
    }


def transform_batch(rows: list[dict], min_chars: int, seen: set) -> tuple[list[dict], list[dict]]:
    """Renvoie (lignes_ok, lignes_rejetées). `seen` (clés déjà vues) est partagé entre lots pour le dédoublonnage."""
    ok, rejected = [], []
    for row in rows:
        reason = validate(row, min_chars)
        if reason is None:
            key = (row["user_id"], row["parent_asin"], clean_text(row["text"]))  # le timestamp peut varier de quelques ms
            if key in seen:
                reason = "doublon"
            else:
                seen.add(key)
        if reason:
            rejected.append({"reason": reason, "row": {k: row.get(k) for k in ("parent_asin", "user_id", "rating", "timestamp")}})
        else:
            ok.append(enrich(row))
    return ok, rejected
