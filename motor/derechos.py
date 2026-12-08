"""Emisiones estimadas por derechos de la competición (config/derechos.yaml).

Solo se aplican cuando no hay ninguna emisión confirmada. Salen con `confidence: estimated`.
"""
from __future__ import annotations

import re

from .config import Config
from .modelos import Emision, Partido
from .normalizar import plano

FUENTE_DERECHOS = "derechos"


def canales_estimados(cfg: Config, deporte: str, competicion_clave: str, competicion: str) -> list[str]:
    d = cfg.derechos
    if deporte == "tennis":
        nombre = plano(competicion)
        for regla in d.get("tenis", []):
            if re.search(regla["patron"], nombre):
                return list(regla["canales"])
        return []
    return list(d.get("reglas", {}).get(competicion_clave, []))


def emisiones_estimadas(cfg: Config, p: Partido) -> list[Emision]:
    ids = canales_estimados(cfg, p.deporte, p.competicion_clave, p.competicion)
    return [cfg.catalogo.emision(cfg.catalogo.canales[i], "estimated", [FUENTE_DERECHOS]) for i in ids]
