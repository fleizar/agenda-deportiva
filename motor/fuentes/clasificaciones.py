"""Clasificaciones (LaLiga y Champions: ESPN; Euroliga: feed de incrowdsports; Liga Endesa: Wikipedia) y ranking ATP (ESPN).

Cada lector devuelve `([objeto], EstadoFuente)` y nunca lanza (`protegida`). La caché por fuente y el intervalo mínimo los
gestiona el orquestador (`motor/__main__.py`). Las zonas (Champions, descenso, play-off…) salen de ESPN o de
`clasificaciones.yaml`; ninguna fuente da la forma de los últimos partidos, así que `form` queda vacío.
"""
from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timezone

from selectolax.lexbor import LexborHTMLParser

from ..config import Config
from ..modelos import (Clasificacion, EstadoFuente, FilaClasificacion, FilaRanking, GrupoClasificacion, RankingAtp,
                       ZonaClasificacion)
from ..normalizar import plano
from ..proveedor import ErrorFuente, Proveedor, Recurso
from .base import protegida

log = logging.getLogger("motor.clasificaciones")


def nombre_fuente(clave: str) -> str:
    return f"clasif_{clave}"


FUENTE_ATP = "ranking_atp"


def _entero(valor, defecto=None):
    try:
        if isinstance(valor, float):
            return int(round(valor))
        return int(str(valor).replace("−", "-").replace("+", "").replace("\xa0", "").strip())
    except (TypeError, ValueError):
        return defecto


def _decimal(valor):
    try:
        return float(str(valor).replace(",", ".").replace("−", "-").strip())
    except (TypeError, ValueError):
        return None


def _https(url):
    return url if isinstance(url, str) and url.startswith("https://") else None


def _hex(color):
    """`##c6d1e0` (typo de ESPN) -> `#c6d1e0`; None si no es un color."""
    m = re.search(r"#[0-9a-fA-F]{6}", color or "")
    return m.group(0).upper() if m else None


def _entidad_de(cfg: Config, nombre: str, deporte: str) -> str | None:
    """Entidad seguida con ese nombre en ese deporte (el «Real Madrid» de fútbol no es el de baloncesto)."""
    return next((e.id for e in cfg.entidades if e.deporte == deporte and e.es_este(nombre)), None)


def _zona_por_posicion(zonas_cfg: list[dict], posicion: int):
    return next((z for z in zonas_cfg if z["desde"] <= posicion <= z["hasta"]), None)


def _zonas_de_config(zonas_cfg: list[dict]) -> list[ZonaClasificacion]:
    return [ZonaClasificacion(id=z["id"], label=z["etiqueta"], kind=z["tipo"], color=z.get("color")) for z in zonas_cfg]


# ------------------------------------------------------------------------------------------------
# ESPN (fútbol)
# ------------------------------------------------------------------------------------------------
def _stats(entrada: dict) -> dict:
    return {s.get("name"): s.get("value") for s in entrada.get("stats", []) if isinstance(s, dict)}


def interpretar_espn(datos: dict, cfg: Config, clave: str, ahora: datetime) -> Clasificacion:
    conf = cfg.clasificaciones["competiciones"][clave]
    comp = cfg.competiciones[clave]
    hijos = datos.get("children")
    if not isinstance(hijos, list) or not hijos:
        raise ErrorFuente("la respuesta de ESPN no trae `children`")
    mapa_plano = {plano(k): v for k, v in cfg.clasificaciones["zonas_espn"].items()}
    zonas: dict[str, ZonaClasificacion] = {}
    grupos: list[GrupoClasificacion] = []
    temporada = None
    for hijo in hijos:
        tabla = hijo.get("standings") or {}
        entradas = tabla.get("entries")
        if not isinstance(entradas, list) or not entradas:
            continue
        temporada = temporada or (re.search(r"\d{4}-\d{2,4}", str(tabla.get("seasonDisplayName", ""))) or [None])[0] \
            or hijo.get("abbreviation")
        filas = []
        for i, e in enumerate(entradas):
            s = _stats(e)
            equipo = e["team"]
            nota = e.get("note") or {}
            z = mapa_plano.get(plano(nota.get("description"))) if nota else None
            zona_id = None
            if nota:
                z = z or {"id": plano(nota.get("description")).replace(" ", "_"), "etiqueta": nota.get("description"), "tipo": "media"}
                zona_id = z["id"]
                zonas.setdefault(zona_id, ZonaClasificacion(id=zona_id, label=z["etiqueta"], kind=z["tipo"], color=_hex(nota.get("color"))))
            logos = equipo.get("logos") or []
            logo = next((_https(l.get("href")) for l in logos if "default" in (l.get("rel") or [])), None) or \
                next((_https(l.get("href")) for l in logos), None)
            nombre = cfg.nombre_rival(equipo.get("displayName") or equipo.get("name") or "")
            filas.append((s.get("rank") or i + 1, FilaClasificacion(
                position=_entero(s.get("rank"), i + 1), team=nombre, team_code=equipo.get("abbreviation"), logo_url=logo,
                played=_entero(s.get("gamesPlayed")), won=_entero(s.get("wins")), drawn=_entero(s.get("ties")),
                lost=_entero(s.get("losses")), points=_entero(s.get("points")), diff=_entero(s.get("pointDifferential")),
                zone=zona_id,
                entity_id=next((x.id for x in cfg.entidades if x.espn_equipo and str(x.espn_equipo) == str(equipo.get("id"))), None),
            )))
        filas.sort(key=lambda t: t[0])
        grupos.append(GrupoClasificacion(name=hijo.get("name") if len(hijos) > 1 else None, rows=[f for _, f in filas]))
    if not grupos:
        raise ErrorFuente("ESPN no trae ninguna tabla")
    return Clasificacion(id=clave, name=comp.nombre, sport="football", season=temporada, updated_utc=ahora,
                         source="ESPN", groups=grupos, zones=list(zonas.values()))


@protegida("clasif_espn")
def leer_espn(cfg: Config, proveedor: Proveedor, ahora: datetime, clave: str):
    conf = cfg.clasificaciones["competiciones"][clave]
    texto = proveedor.texto(Recurso(nombre_fuente(clave), conf["url"], f"clasificaciones/espn-{clave}.json"))
    try:
        datos = json.loads(texto)
    except ValueError as e:
        raise ErrorFuente(f"JSON ilegible: {e}") from e
    c = interpretar_espn(datos, cfg, clave, ahora)
    return [c], EstadoFuente(ok=True, last_ok_utc=ahora, events=sum(len(g.rows) for g in c.groups))


# ------------------------------------------------------------------------------------------------
# Euroliga (baloncesto)
# ------------------------------------------------------------------------------------------------
def _ronda_actual(rondas: list[dict], ahora: datetime) -> int:
    """Última ronda que ya ha empezado (las fechas del feed vienen sin zona: se toman como UTC)."""
    empezadas = []
    for r in rondas:
        try:
            ini = datetime.fromisoformat(r["minGameStartDate"]).replace(tzinfo=timezone.utc)
        except (KeyError, ValueError, TypeError):
            continue
        if ini <= ahora:
            empezadas.append(int(r["round"]))
    if not empezadas:
        raise ErrorFuente("la Euroliga no tiene ninguna ronda empezada")
    return max(empezadas)


def interpretar_euroliga(datos: list, cfg: Config, ronda: int, ahora: datetime) -> Clasificacion:
    conf = cfg.clasificaciones["competiciones"]["euroliga"]
    if not isinstance(datos, list) or not datos or not datos[0].get("standings"):
        raise ErrorFuente(f"la ronda {ronda} no tiene tabla")
    grupo = datos[0]
    filas = []
    for s in grupo["standings"]:
        club, d = s["club"], s["data"]
        pos = _entero(d.get("position"))
        if pos is None:
            continue
        jugados, ganados, perdidos = _entero(d.get("gamesPlayed")), _entero(d.get("gamesWon")), _entero(d.get("gamesLost"))
        pf, pc = _entero(d.get("pointsFavour")), _entero(d.get("pointsAgainst"))
        zona = _zona_por_posicion(conf["zonas"], pos)
        filas.append(FilaClasificacion(
            position=pos, team=cfg.nombre_rival(club.get("name") or club.get("editorialName") or ""), team_code=club.get("code"),
            logo_url=_https((club.get("images") or {}).get("crest")), played=jugados, won=ganados, lost=perdidos,
            win_pct=round(100.0 * ganados / jugados, 1) if jugados else None,
            diff=pf - pc if pf is not None and pc is not None else None,
            zone=zona["id"] if zona else None,
            entity_id=next((x.id for x in cfg.entidades if x.euroliga_codigo and x.euroliga_codigo == club.get("code")), None),
        ))
    filas.sort(key=lambda f: f.position)
    codigo = (grupo.get("group") or {}).get("seasonCode") or ""
    anio = _entero(codigo[1:]) if codigo[:1] == "E" else None
    return Clasificacion(
        id="euroliga", name=cfg.competiciones["euroliga"].nombre, sport="basketball",
        season=f"{anio}-{str(anio + 1)[2:]}" if anio else None, note=f"Tras la jornada {ronda}", updated_utc=ahora,
        source="Euroliga (feed oficial)", groups=[GrupoClasificacion(rows=filas)], zones=_zonas_de_config(conf["zonas"]))


@protegida("clasif_euroliga")
def leer_euroliga(cfg: Config, proveedor: Proveedor, ahora: datetime):
    conf = cfg.clasificaciones["euroliga"]
    nombre = nombre_fuente("euroliga")
    try:
        rondas = json.loads(proveedor.texto(Recurso(nombre, conf["rondas"], "clasificaciones/euroliga-rondas.json")))["data"]
    except (ValueError, KeyError, TypeError) as e:
        raise ErrorFuente(f"lista de rondas ilegible: {e}") from e
    actual = _ronda_actual(rondas, ahora)
    ultimo_error: Exception | None = None
    for ronda in range(actual, max(actual - int(conf["intentos"]), 0), -1):
        try:
            texto = proveedor.texto(Recurso(nombre, conf["tabla"].format(ronda=ronda), f"clasificaciones/euroliga-ronda-{ronda}.json"))
            c = interpretar_euroliga(json.loads(texto), cfg, ronda, ahora)
            return [c], EstadoFuente(ok=True, last_ok_utc=ahora, events=len(c.groups[0].rows))
        except (ErrorFuente, ValueError) as e:   # ronda aún sin tabla (`[]`) o sin muestra: se prueba la anterior
            ultimo_error = e
    raise ErrorFuente(f"ninguna de las últimas rondas tiene tabla: {ultimo_error}")


# ------------------------------------------------------------------------------------------------
# Liga Endesa (Wikipedia)
# ------------------------------------------------------------------------------------------------


def interpretar_wikipedia_acb(html: str, cfg: Config, ahora: datetime) -> Clasificacion:
    conf = cfg.clasificaciones["competiciones"]["liga_endesa"]
    arbol = LexborHTMLParser(html)
    for tabla in arbol.css("table"):
        filas = tabla.css("tr")
        if len(filas) < 10:
            continue
        cab = [plano(c.text(strip=True)) for c in filas[0].css("th,td")]
        if cab[1:5] != ["equipo", "j", "g", "p"] or cab[-3:] != ["pf", "pc", "dp"]:
            continue
        salida = []
        for fila in filas[1:]:
            celdas = [c.text(strip=True) for c in fila.css("th,td")]
            if len(celdas) != len(cab):
                continue
            pos = _entero(celdas[0])
            if pos is None:
                continue
            equipo = re.sub(r"\[[^\]]*\]", "", celdas[1]).strip()
            zona = _zona_por_posicion(conf["zonas"], pos)
            salida.append(FilaClasificacion(
                position=pos, team=cfg.nombre_rival(equipo), played=_entero(celdas[2]), won=_entero(celdas[3]), lost=_entero(celdas[4]),
                win_pct=None if _entero(celdas[2]) in (None, 0) else round(100.0 * (_entero(celdas[3], 0)) / _entero(celdas[2]), 1),
                diff=_entero(celdas[8]), zone=zona["id"] if zona else None, entity_id=_entidad_de(cfg, equipo, "basketball")))
        if len(salida) < 10:
            raise ErrorFuente("la tabla de la Liga Endesa en Wikipedia tiene menos de 10 equipos")
        salida.sort(key=lambda f: f.position)
        jugados = [f.played for f in salida if f.played is not None]
        return Clasificacion(
            id="liga_endesa", name=cfg.competiciones["liga_endesa"].nombre, sport="basketball", season=conf.get("temporada"),
            note=f"Tras {max(jugados)} jornadas" if jugados else None, updated_utc=ahora, source="Wikipedia (es)",
            groups=[GrupoClasificacion(rows=salida)], zones=_zonas_de_config(conf["zonas"]))
    raise ErrorFuente("no se encuentra la tabla de clasificación en la página de Wikipedia (¿cambió el formato o la temporada?)")


@protegida("clasif_liga_endesa")
def leer_liga_endesa(cfg: Config, proveedor: Proveedor, ahora: datetime):
    conf = cfg.clasificaciones["competiciones"]["liga_endesa"]
    html = proveedor.texto(Recurso(nombre_fuente("liga_endesa"), conf["url"], "clasificaciones/wikipedia-acb.html"))
    c = interpretar_wikipedia_acb(html, cfg, ahora)
    return [c], EstadoFuente(ok=True, last_ok_utc=ahora, events=len(c.groups[0].rows))


# ------------------------------------------------------------------------------------------------
# Ranking ATP (ESPN)
# ------------------------------------------------------------------------------------------------
def interpretar_atp(datos: dict, cfg: Config, ahora: datetime) -> RankingAtp:
    conf = cfg.clasificaciones["atp"]
    rankings = datos.get("rankings")
    if not isinstance(rankings, list) or not rankings or not rankings[0].get("ranks"):
        raise ErrorFuente("la respuesta de ESPN no trae `rankings`")
    r = rankings[0]
    tenistas = [e for e in cfg.entidades if e.deporte == "tennis"]
    filas = []
    for x in r["ranks"]:
        a = x.get("athlete") or {}
        nombre = a.get("displayName") or ""
        pos = _entero(x.get("current"))
        if pos is None or not nombre:
            continue
        ent = next((e for e in tenistas if e.es_este(nombre)), None)
        if pos > int(conf["maximo"]) and ent is None:
            continue
        previo = _entero(x.get("previous"))
        pais = a.get("citizenshipCountry")
        if isinstance(pais, dict):
            pais = pais.get("abbreviation")
        filas.append(FilaRanking(
            position=pos, previous=previo, movement=(previo - pos) if previo else None, player=nombre,
            country=pais if isinstance(pais, str) else None, flag_url=_https(a.get("flag")),
            points=_entero(round(x["points"])) if isinstance(x.get("points"), (int, float)) else None,
            entity_id=ent.id if ent else None))
    filas.sort(key=lambda f: f.position)
    try:
        actualizado = datetime.fromisoformat(str(r.get("update")).replace("Z", "+00:00")).astimezone(timezone.utc)
    except ValueError:
        actualizado = None
    return RankingAtp(updated_utc=actualizado, source="ESPN", rows=filas)


@protegida(FUENTE_ATP)
def leer_atp(cfg: Config, proveedor: Proveedor, ahora: datetime):
    conf = cfg.clasificaciones["atp"]
    texto = proveedor.texto(Recurso(FUENTE_ATP, conf["url"], "clasificaciones/espn-atp.json"))
    try:
        datos = json.loads(texto)
    except ValueError as e:
        raise ErrorFuente(f"JSON ilegible: {e}") from e
    r = interpretar_atp(datos, cfg, ahora)
    return [r], EstadoFuente(ok=True, last_ok_utc=ahora, events=len(r.rows))


# ------------------------------------------------------------------------------------------------
# Catálogo de lectores: (nombre de la fuente, función, tipo de intervalo, modelo)
# ------------------------------------------------------------------------------------------------
def lectores(cfg: Config) -> list[tuple[str, callable, str, type]]:
    """Un lector por tabla configurada y el del ranking ATP. `tipo` indica qué intervalo mínimo usa."""
    salida = []
    for clave, conf in cfg.clasificaciones["competiciones"].items():
        if conf["fuente"] == "espn":
            fn = (lambda c, p, a, k=clave: leer_espn(c, p, a, k))
        elif conf["fuente"] == "euroliga":
            fn = leer_euroliga
        elif conf["fuente"] == "wikipedia_acb":
            fn = leer_liga_endesa
        else:
            continue
        salida.append((nombre_fuente(clave), fn, "tablas", Clasificacion))
    salida.append((FUENTE_ATP, leer_atp, "atp", RankingAtp))
    return salida


def nombres_fuentes(cfg: Config) -> list[str]:
    return [n for n, *_ in lectores(cfg)]
