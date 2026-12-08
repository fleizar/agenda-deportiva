"""Emisiones estimadas por derechos de la competición (config/derechos.yaml).

Solo se aplican cuando no hay ninguna emisión confirmada. Salen con `confidence: estimated`.
"""
from __future__ import annotations

import re

from .config import Config
from .modelos import Emision, Partido
from .normalizar import plano

FUENTE_DERECHOS = "derechos"


def _emision(canales: dict, canal_id: str) -> Emision:
    c = canales[canal_id]
    return Emision(
        channel_id=canal_id, channel_name=c["nombre"], platform=c["plataforma"],
        is_free_to_air=bool(c["abierto"]), scope=c.get("ambito", "national"),
        dial=None, confidence="estimated", sources=[FUENTE_DERECHOS],
    )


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
    return [_emision(cfg.derechos["canales"], i) for i in ids]
