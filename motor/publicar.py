"""Escritura de `agenda.json` y `estado.json`."""
from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path

from .config import Config
from .modelos import Agenda, Clasificacion, RankingAtp, CanalPublico, EntidadPublica, EstadoFuente, EstadoTenis, Evento
from .normalizar import utc_a_madrid_fecha


def filtrar_ventana(cfg: Config, eventos: list[Evento], ahora: datetime) -> list[Evento]:
    desde = ahora - timedelta(hours=cfg.umbrales["publicar_horas_atras"])
    hasta = ahora + timedelta(days=cfg.umbrales["publicar_dias_adelante"])
    return [e for e in eventos if desde <= e.start_time_utc <= hasta]


def estado_tenis(eventos: list[Evento], ahora: datetime) -> EstadoTenis:
    """Torneo en curso (hoy, hora de Madrid) o próximo, a partir de los eventos de Alcaraz."""
    tenis = sorted((e for e in eventos if e.sport == "tennis"), key=lambda e: e.start_time_utc)
    hoy = utc_a_madrid_fecha(ahora)
    actual = next((e for e in tenis if utc_a_madrid_fecha(e.start_time_utc) == hoy), None)
    futuro = next((e for e in tenis if utc_a_madrid_fecha(e.start_time_utc) > hoy), None)
    return EstadoTenis(
        current_tournament=actual.competition if actual else None,
        next_tournament=futuro.competition if futuro else None,
        next_start=utc_a_madrid_fecha(futuro.start_time_utc).isoformat() if futuro else None,
    )


def canales_usados(cfg: Config, eventos: list[Evento]) -> list[CanalPublico]:
    """Catálogo de los canales que aparecen en alguna emisión, en el orden de `canales.yaml`."""
    usados = {b.channel_id for e in eventos for b in e.broadcasts}
    salida = []
    for c in cfg.catalogo.canales.values():
        if c.id in usados:
            salida.append(CanalPublico(
                id=c.id, name=c.nombre, platform=c.plataforma, is_free_to_air=c.abierto, scope=c.ambito,
                venue_only=c.solo_hosteleria, dial=c.dial if c.dial else None, logo_url=c.logo_url))
    return salida


def entidades_publicas(cfg: Config) -> list[EntidadPublica]:
    """Entidades de `entidades.yaml` con los colores y escudos de `recursos/marca/entidades_marca.json`."""
    salida = []
    for e in cfg.entidades:
        m = cfg.marca.get(e.id, {})
        salida.append(EntidadPublica(
            id=e.id, name=m.get("nombre", e.nombre), abbreviation=m.get("abreviatura"), sport=e.deporte,
            shape=m.get("forma"), colors=m.get("colores", {}), crest_urls=m.get("escudo_urls", []),
            fallback_svg=m.get("svg_respaldo")))
    return salida


def construir_agenda(cfg: Config, eventos: list[Evento], estados: dict[str, EstadoFuente], ahora: datetime,
                     clasificaciones: list[Clasificacion] | None = None, atp: RankingAtp | None = None) -> Agenda:
    visibles = filtrar_ventana(cfg, eventos, ahora)
    return Agenda(generated_utc=ahora, sources=estados, tennis_status=estado_tenis(visibles, ahora),
                  channels=canales_usados(cfg, visibles), entities=entidades_publicas(cfg), events=visibles,
                  standings=clasificaciones or [], atp_ranking=atp)


def escribir(agenda: Agenda, salida: Path, cache: list[dict] | None = None) -> None:
    salida.mkdir(parents=True, exist_ok=True)
    (salida / "agenda.json").write_text(
        json.dumps(agenda.model_dump(mode="json"), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    from .ics import generar
    with open(salida / "agenda.ics", "w", encoding="utf-8", newline="") as f:
        f.write(generar(agenda))
    estado = {"generated_utc": agenda.model_dump(mode="json")["generated_utc"],
              "sources": agenda.model_dump(mode="json")["sources"],
              "cache": cache or []}
    (salida / "estado.json").write_text(json.dumps(estado, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
