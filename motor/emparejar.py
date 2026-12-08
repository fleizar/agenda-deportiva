"""Emparejamiento de los partidos del calendario con la EPG (PLAN.md, «Estrategia de emparejamiento»).

El motor no busca nombres sueltos en toda la guía: parte de cada evento del calendario y busca en la EPG
las emisiones que encajan. Los siete pasos del plan y dónde están:

  1. Lista blanca de canales ......... `canales.yaml`; `epg_doblem.leer` descarta el resto al leer.
  2. Lectura en flujo ................ `epg_doblem.leer_xmltv` (iterparse sobre el .gz, próximos 8 días).
  3. Descarte por tipo ............... `descartado`: resúmenes, previas, highlights, categorías no deportivas.
  4. Ventana de hora ................. `en_ventana`: de 25 min antes a 15 min después del inicio.
  5. Análisis del título ............. `analizar_titulo`: «Jornada N: A - B», «A vs B», «A/B» (euskera).
  6. Puntuación ...................... `coincide`: entidad exacta + rival (rapidfuzz ≥ 80) + competición.
  7. Casos especiales ................ ETB «Retransmisión deportiva» y sesiones de Eurosport («probable»).

Las coincidencias se unen (no sustituyen) a las emisiones de futbolenlatv: si coinciden en un canal, la
emisión guarda las dos fuentes. Las estimadas por derechos solo sobreviven si no hay ninguna confirmada.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Optional

from .canales import ORDEN_CONFIANZA, añadir
from .config import Config, Entidad
from .fuentes.epg_doblem import Programa
from .modelos import Evento
from .normalizar import MADRID, plano, similitud, utc_a_madrid_fecha

log = logging.getLogger("motor.emparejar")

_COLOR = re.compile(r"\[/?COLOR[^\]]*\]")
_DIRECTO = re.compile(r"^\s*DIRECTO\b\s*[:·\-]?\s*", re.IGNORECASE)
_TEMPORADA = re.compile(r"\bT(\d{2}/\d{2}|\d{4})\b")
_SEPARADOR = re.compile(r"\s+(?:-|–|—|vs\.?)\s+", re.IGNORECASE)
_PARTES = re.compile(r"\s+·\s+")
_BARRA_EUSKERA = re.compile(r"[^\W\d_]\s*/\s*[^\W\d_]")  # «Baskonia/Obradoiro»; no «2026/2027»


# ----------------------------------------------------------------------------------------------
# Paso 5: análisis del título
# ----------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Analisis:
    local: str
    visitante: str
    competicion: str            # normalizada (puede estar vacía)
    temporada: Optional[str]    # «26/27» o «2026»
    directo: bool


def analizar_titulo(titulo: str) -> Optional[Analisis]:
    """Extrae los dos lados de un título de partido. Devuelve None si no tiene forma de partido.

    Formatos reales (docs/FUENTES.md): `LALIGA EA SPORTS T26/27 · Jornada 15: A - B`,
    `Jornada 6: A - B T26/27 · UEFA Champions League`, `DIRECTO Round Robin: A - B T2026 · Torneo`,
    `Levante UD vs Deportivo Alavés`, `Endesa Liga: Kosner Baskonia/Mombus Obradoiro` (euskera).
    """
    t = _COLOR.sub("", titulo or "").strip()
    directo = bool(_DIRECTO.match(t))
    t = _DIRECTO.sub("", t)
    m = _TEMPORADA.search(t)
    temporada = m.group(1) if m else None
    t = _TEMPORADA.sub("", t)
    partes = [p.strip() for p in _PARTES.split(t) if p.strip()]
    idx = next((i for i, p in enumerate(partes) if _SEPARADOR.search(p)), None)
    euskera = False
    if idx is None:  # formato euskera «A/B»: solo vale tras un prefijo «Competición: »
        idx = next((i for i in range(len(partes) - 1, -1, -1)
                    if ": " in partes[i] and _BARRA_EUSKERA.search(partes[i].split(": ", 1)[1])), None)
        euskera = idx is not None
    if idx is None:
        return None
    cuerpo, prefijo = partes[idx], ""
    if ":" in cuerpo:
        cabeza, cola = cuerpo.split(":", 1)
        if not _SEPARADOR.search(cabeza) and len(cabeza) <= 40:
            prefijo, cuerpo = cabeza.strip(), cola.strip()
    lados = [x.strip() for x in (cuerpo.split("/", 1) if euskera else _SEPARADOR.split(cuerpo, maxsplit=1))]
    if len(lados) != 2 or not all(lados):
        return None
    competicion = plano(" ".join([p for i, p in enumerate(partes) if i != idx] + [prefijo]))
    return Analisis(local=lados[0], visitante=lados[1], competicion=competicion, temporada=temporada, directo=directo)


# ----------------------------------------------------------------------------------------------
# Paso 3: descarte por tipo
# ----------------------------------------------------------------------------------------------
def _contiene(texto_plano: str, expresion_plana: str) -> bool:
    return f" {expresion_plana} " in f" {texto_plano} "


def descartado(cfg: Config, programa: Programa) -> bool:
    """Resúmenes, previas, highlights… y programas cuya categoría no es deportiva."""
    ep = cfg.emparejamiento
    titulo = plano(programa.titulo)
    if any(_contiene(titulo, plano(x)) for x in ep["descartar_titulo"]):
        return True
    if programa.categorias:
        deportivas = [plano(x) for x in ep["categorias_deportivas"]]
        if not any(k in plano(c) for c in programa.categorias for k in deportivas):
            return True
    return False


def deporte_de_categorias(cfg: Config, programa: Programa) -> Optional[str]:
    for deporte, claves in cfg.emparejamiento["categoria_deporte"].items():
        for c in programa.categorias:
            if any(plano(k) in plano(c) for k in claves):
                return deporte
    return None


# ----------------------------------------------------------------------------------------------
# Pasos 4 y 6: ventana y puntuación
# ----------------------------------------------------------------------------------------------
def temporadas_validas(dia: date) -> set[str]:
    """Temporada de un día: de julio a junio (`26/27`) y año natural (`2026`, tenis)."""
    inicio = dia.year if dia.month >= 7 else dia.year - 1
    return {f"{inicio % 100:02d}/{(inicio + 1) % 100:02d}", str(dia.year)}


def en_ventana(cfg: Config, ev: Evento, programa: Programa) -> bool:
    """La emisión empieza entre 25 min antes y 15 min después del partido. Con hora «por confirmar»
    (marcador a las 12:00) no hay hora que comparar: vale el mismo día de Madrid."""
    if ev.time_status == "tbd":
        return utc_a_madrid_fecha(programa.inicio_utc) == utc_a_madrid_fecha(ev.start_time_utc)
    u = cfg.umbrales
    delta = programa.inicio_utc - ev.start_time_utc
    return -timedelta(minutes=u["epg_ventana_antes_min"]) <= delta <= timedelta(minutes=u["epg_ventana_despues_min"])


def _competicion_compatible(cfg: Config, ev: Evento, texto: str, implicita: Optional[str]) -> bool:
    comp = cfg.competicion_por_nombre(ev.sport, ev.competition)
    if texto:
        alias = set(comp.alias) if comp else set()
        alias.add(plano(ev.competition))
        return any(_contiene(texto, a) for a in alias if a)
    return bool(implicita and comp and comp.clave == implicita)


def _rival_del_evento(ev: Evento, ent: Entidad) -> str:
    return ev.away_team if ev.home_team == ent.nombre_equipo else ev.home_team


def coincide(cfg: Config, ev: Evento, programa: Programa, analisis: Analisis, ent: Entidad) -> bool:
    """Entidad presente (obligatorio) + rival con similitud ≥ umbral + competición compatible + temporada."""
    if ent.es_este(analisis.local):
        rival = analisis.visitante
    elif ent.es_este(analisis.visitante):
        rival = analisis.local
    else:
        return False
    if ent.excluido(programa.titulo):
        return False
    deporte = deporte_de_categorias(cfg, programa)
    if deporte and deporte != ev.sport:
        return False
    if analisis.temporada and analisis.temporada not in temporadas_validas(utc_a_madrid_fecha(ev.start_time_utc)):
        return False
    implicita = cfg.catalogo.competicion_implicita(programa.canal_epg)
    if not _competicion_compatible(cfg, ev, analisis.competicion, implicita):
        return False
    return similitud(rival, _rival_del_evento(ev, ent), cfg.ignorar) >= cfg.umbrales["rival_similitud"]


# ----------------------------------------------------------------------------------------------
# Unión de emisiones
# ----------------------------------------------------------------------------------------------
def finalizar(cfg: Config, ev: Evento) -> None:
    """Las estimadas por derechos solo valen sin ninguna confirmada (los canales de hostelería no cuentan).
    Orden: primero la lista de futbolenlatv tal cual (`order`), después el resto."""
    if any(b.confidence == "confirmed" and not b.venue_only for b in ev.broadcasts):
        ev.broadcasts = [b for b in ev.broadcasts if b.confidence != "estimated"]
    ev.broadcasts.sort(key=lambda b: (b.order is None, b.order or 0, ORDEN_CONFIANZA[b.confidence],
                                      b.is_free_to_air is False, b.channel_name))
    fuentes = set(ev.sources) | {x for b in ev.broadcasts for x in b.sources}
    if not any(b.confidence == "estimated" for b in ev.broadcasts):
        fuentes.discard("derechos")
    ev.sources = sorted(fuentes)


# ----------------------------------------------------------------------------------------------
# Aplicación sobre los eventos
# ----------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Coincidencia:
    evento_id: str
    programa: Programa
    directo: bool


def _preparar(cfg: Config, programas: list[Programa]) -> list[tuple[Programa, Optional[Analisis]]]:
    return [(p, analizar_titulo(p.titulo)) for p in programas if not descartado(cfg, p)]


def buscar(cfg: Config, eventos: list[Evento], programas: list[Programa]) -> list[Coincidencia]:
    """Pasos 3 a 6: coincidencias de partido (una por evento y canal, la mejor)."""
    preparados = [(p, a) for p, a in _preparar(cfg, programas) if a is not None]
    encontradas: list[Coincidencia] = []
    for ev in eventos:
        mejores: dict[str, tuple[tuple, Coincidencia]] = {}
        for programa, an in preparados:
            if not en_ventana(cfg, ev, programa):
                continue
            if not any(coincide(cfg, ev, programa, an, cfg.entidad(i)) for i in ev.entity_ids):
                continue
            distancia = abs((programa.inicio_utc - ev.start_time_utc).total_seconds())
            clave = (not an.directo, distancia)
            actual = mejores.get(programa.canal_id)
            if actual is None or clave < actual[0]:
                mejores[programa.canal_id] = (clave, Coincidencia(ev.id, programa, an.directo))
        encontradas += [c for _, c in mejores.values()]
    return encontradas


@dataclass(frozen=True)
class DiscrepanciaHora:
    evento_id: str
    canales: tuple[str, ...]          # canales de la guía que emiten el partido en directo
    hora_calendario: datetime
    hora_guia: datetime               # inicio de la emisión
    hora_madrid: str                  # inicio redondeado al cuarto de hora siguiente, «HH:MM» de Madrid
    hora_nueva: datetime              # el mismo instante en UTC
    accion: str                       # «marcada_estimada», «hora_de_la_guia» o «sin_cambio»
    motivo: str = ""                  # por qué no se hizo nada (solo con «sin_cambio»)


def cuarto_de_hora_siguiente(valor: datetime) -> datetime:
    """12:21 -> 12:30; 12:30 -> 12:30; 12:31 -> 12:45."""
    base = valor.replace(second=0, microsecond=0)
    resto = base.minute % 15
    if resto == 0 and valor == base:
        return base
    return base + timedelta(minutes=15 - resto)


_TOLERANCIA_EMISIONES = timedelta(minutes=30)


def contrastar_horas(cfg: Config, eventos: list[Evento], programas: list[Programa]) -> list[DiscrepanciaHora]:
    """Contrasta la hora del calendario con las emisiones en directo de la guía (PLAN.md, regla de la hora).

    La guía NUNCA mueve la hora de un partido que futbolenlatv o una fuente oficial ya fijan (futbolenlatv es
    más precisa que la guía de los operadores, cuyas emisiones empiezan antes del partido):
      - emisión en directo del mismo día fuera de la ventana de -25/+15 min -> se conserva la hora del
        calendario, el partido pasa a `estimated` con la nota «La guía de TV lo sitúa a las HH:MM» y esa
        emisión NO se cuenta como confirmada (queda fuera de la ventana);
      - hora oficial (Euroliga, ESPN `timeValid`, excepciones.yaml): no se toca nada, solo se registra;
      - partido sin hora en ninguna otra fuente («PD»): la hora de la guía, redondeada al cuarto de hora
        siguiente, se usa como `estimated`.
    No cuentan las reposiciones (sin «DIRECTO»), previas, resúmenes ni emisiones de otro día, ni si otra
    emisión en directo ya cuadra con el calendario, ni si las emisiones en directo no coinciden entre sí.
    """
    preparados = [(p, a) for p, a in _preparar(cfg, programas) if a is not None and a.directo]
    resultado: list[DiscrepanciaHora] = []
    for ev in eventos:
        dia = utc_a_madrid_fecha(ev.start_time_utc)
        mismo_dia = [p for p, a in preparados if utc_a_madrid_fecha(p.inicio_utc) == dia
                     and any(coincide(cfg, ev, p, a, cfg.entidad(i)) for i in ev.entity_ids)]
        pd = ev.time_status == "tbd"
        if pd:
            candidatas = mismo_dia
        else:
            if any(en_ventana(cfg, ev, p) for p in mismo_dia):
                continue  # otra emisión en directo cuadra con el calendario
            candidatas = mismo_dia
        if not candidatas:
            continue
        inicio = min(p.inicio_utc for p in candidatas)
        nueva = cuarto_de_hora_siguiente(inicio)
        hora_madrid = nueva.astimezone(MADRID).strftime("%H:%M")
        canales = tuple(sorted({p.canal_id for p in candidatas}))
        motivo = ""
        if max(p.inicio_utc for p in candidatas) - inicio > _TOLERANCIA_EMISIONES:
            motivo = "las emisiones en directo no coinciden entre sí"
        elif ev.hora_oficial:
            motivo = "la hora la confirma una fuente oficial"
        antes = ev.start_time_utc
        accion = "sin_cambio" if motivo else ("hora_de_la_guia" if pd else "marcada_estimada")
        if accion == "hora_de_la_guia":
            ev.start_time_utc, ev.time_status, ev.time_note = nueva, "estimated", cfg.textos["hora_segun_guia"]
        elif accion == "marcada_estimada":
            ev.time_status, ev.time_note = "estimated", cfg.textos["guia_situa"].format(hora=hora_madrid)
        resultado.append(DiscrepanciaHora(ev.id, canales, antes, inicio, hora_madrid, nueva, accion, motivo))
    return resultado


def _retransmisiones(cfg: Config, ev: Evento, programas: list[Programa], canales: list[str]) -> list[Programa]:
    """Paso 7 (ETB): «Retransmisión deportiva» sin equipos en el título, dentro de la ventana del partido."""
    marca = plano(cfg.emparejamiento["retransmision_sin_equipos"])
    return [p for p in programas if p.canal_id in canales and _contiene(plano(p.titulo), marca)
            and en_ventana(cfg, ev, p)]


def _sesiones_torneo(cfg: Config, ev: Evento, programas: list[Programa]) -> list[Programa]:
    """Paso 7 (Eurosport): sesión de un torneo de Alcaraz que cubre la hora prevista del partido."""
    conf = cfg.emparejamiento["sesion_torneo"]
    if ev.sport != "tennis" or not any(_contiene(plano(ev.competition), plano(t)) for t in conf["torneos"]):
        return []
    dia = utc_a_madrid_fecha(ev.start_time_utc)
    encontrados = []
    for p in programas:
        if p.canal_id not in conf["canales"] or descartado(cfg, p):
            continue
        titulo = plano(p.titulo)
        if not any(_contiene(titulo, plano(t)) for t in conf["torneos"]):
            continue
        cubre = (utc_a_madrid_fecha(p.inicio_utc) == dia if ev.time_status == "tbd"
                 else p.inicio_utc <= ev.start_time_utc < p.fin_utc)
        if cubre:
            encontrados.append(p)
    return encontrados


def aplicar(cfg: Config, eventos: list[Evento], programas: list[Programa],
            excepciones: Optional[dict[str, list[dict]]] = None) -> int:
    """Añade a cada evento las emisiones que confirma la EPG. Devuelve cuántas emisiones se han añadido.

    `excepciones` (evento.id -> filas de `emisiones` de excepciones.yaml) activa el caso especial de ETB.
    """
    cat = cfg.catalogo
    por_id = {e.id: e for e in eventos}
    añadidas = 0
    for c in buscar(cfg, eventos, programas):
        ev = por_id[c.evento_id]
        # Un partido sin «DIRECTO» y sin hora (tenis «PD») podría ser una repetición: solo «probable»
        confianza = "confirmed" if (c.directo or ev.time_status != "tbd") else "probable"
        añadir(ev, cat.emision(cat.canales[c.programa.canal_id], confianza, [c.programa.fuente]))
        añadidas += 1
    for ev in eventos:
        for fila in (excepciones or {}).get(ev.id, []):
            for p in _retransmisiones(cfg, ev, programas, list(fila.get("retransmision_en", []))):
                añadir(ev, cat.emision(cat.canales[p.canal_id], "confirmed", [p.fuente, "excepciones"]))
                añadidas += 1
        conf = cfg.emparejamiento["sesion_torneo"]
        for p in _sesiones_torneo(cfg, ev, programas):
            añadir(ev, cat.emision(cat.canales[p.canal_id], "probable", [p.fuente], nota=conf["nota"]))
            añadidas += 1
    return añadidas
