"""Normalización de nombres y comparación de rivales."""
from __future__ import annotations

import re
import unicodedata
from datetime import date, datetime, time, timezone
from zoneinfo import ZoneInfo

from rapidfuzz import fuzz

MADRID = ZoneInfo("Europe/Madrid")


def plano(texto: str | None) -> str:
    """Minúsculas, sin tildes, sin puntuación y con espacios simples."""
    if not texto:
        return ""
    s = unicodedata.normalize("NFKD", texto)
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return s.strip()


def normalizar_equipo(texto: str | None, ignorar: frozenset[str] = frozenset()) -> str:
    """Como `plano`, quitando patrocinadores y sufijos. Si no queda nada, devuelve el plano."""
    p = plano(texto)
    palabras = [w for w in p.split() if w not in ignorar]
    return " ".join(palabras) if palabras else p


def similitud(a: str | None, b: str | None, ignorar: frozenset[str] = frozenset()) -> float:
    na, nb = normalizar_equipo(a, ignorar), normalizar_equipo(b, ignorar)
    if not na or not nb:
        return 0.0
    return float(fuzz.token_set_ratio(na, nb))


def slug(texto: str | None) -> str:
    return plano(texto).replace(" ", "_")


def madrid_a_utc(dia: date, hora: time) -> datetime:
    """Hora de pared de Madrid -> UTC. Respeta el cambio de hora (último domingo de marzo y octubre)."""
    return datetime.combine(dia, hora, tzinfo=MADRID).astimezone(timezone.utc)


def utc_a_madrid_fecha(valor: datetime) -> date:
    return valor.astimezone(MADRID).date()
