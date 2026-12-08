"""futbolenlatv.es: fechas y horas (la parte de canales llega en la fase 2).

Estructura (ver docs/FUENTES.md): cada día es una `table.tablaPrincipal` con una fila
`tr.cabeceraTabla` (fecha `dd/mm/aaaa`) y una `tr` por partido con `td.hora`, `td.detalles`,
`td.local`, `td.visitante` y `td.canales`.

- La hora (`td.hora`) está en Europe/Madrid. «PD» = hora por determinar.
- Las páginas de equipo de fútbol añaden `meta[itemprop=startDate]` en UTC (sin «Z»): si existe, manda.
- Una página sin tablas de día es un fallo de la fuente (cambio de HTML o bloqueo), no «cero partidos».
"""
from __future__ import annotations

import logging
import re
from datetime import date, datetime, time, timedelta, timezone

from selectolax.lexbor import LexborHTMLParser

from ..config import Config, Entidad
from ..modelos import EstadoFuente, Partido
from ..normalizar import madrid_a_utc, plano, slug
from ..proveedor import ErrorFuente, Proveedor, Recurso
from .base import ResultadoFuente, estado_ok, protegida

log = logging.getLogger("motor.futbolenlatv")

FUENTE = "futbolenlatv"
_FECHA = re.compile(r"(\d{2})/(\d{2})/(\d{4})")
_HORA = re.compile(r"^(\d{1,2}):(\d{2})$")


def recurso(cfg: Config, ruta: str) -> Recurso:
    muestra = "futbolenlatv/" + ruta.strip("/").replace("/", "-") + ".html"
    return Recurso(FUENTE, cfg.futbolenlatv["base"] + ruta, muestra)


def _clases(nodo) -> str:
    return nodo.attributes.get("class") or ""


def _titulos(filas) -> list[str]:
    return [(n.attributes.get("title") or n.text(strip=True)).strip() for n in filas]


def _canal_real(cfg: Config, canales: list[str]) -> bool:
    """¿Hay al menos un canal asignado? Cuentan los conocidos y los desconocidos; no «por confirmar» ni los bares."""
    for c in canales:
        k = cfg.catalogo.clasificar(c)
        if k.tipo == "desconocida" or (k.tipo == "canal" and not k.canal.solo_hosteleria):
            return True
    return False


def _inicio(dia: date, hora: str, meta: str | None) -> tuple[datetime, bool]:
    """Devuelve (inicio UTC, hora_pd). Con «PD» el inicio es un marcador: 12:00 de Madrid."""
    if hora.upper() == "PD":
        return madrid_a_utc(dia, time(12, 0)), True
    m = _HORA.match(hora)
    if not m:
        raise ValueError(f"hora no reconocida: {hora!r}")
    local = madrid_a_utc(dia, time(int(m.group(1)), int(m.group(2))))
    if meta:
        # `startDate` viene en UTC sin «Z». Si discrepa de la hora local, manda `startDate`.
        utc = datetime.fromisoformat(meta.strip()).replace(tzinfo=timezone.utc)
        if utc != local:
            log.info("startDate %s difiere de la hora local %s; se usa startDate", utc, local)
        return utc, False
    return local, False


def interpretar(html: str, cfg: Config, entidades: list[Entidad]) -> list[Partido]:
    arbol = LexborHTMLParser(html)
    tablas = [t for t in arbol.css("table.tablaPrincipal") if t.css_first("tr.cabeceraTabla")]
    if not tablas:
        raise ErrorFuente("la página no contiene tablas de día (¿cambió el HTML o hay un bloqueo?)")
    partidos: list[Partido] = []
    filas_vistas = 0
    for tabla in tablas:
        m = _FECHA.search(tabla.css_first("tr.cabeceraTabla").text(strip=True))
        if not m:
            log.warning("cabecera sin fecha reconocible, tabla descartada")
            continue
        dia = date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        for tr in tabla.css("tr"):
            if "cabeceraTabla" in _clases(tr):
                continue
            filas_vistas += 1
            try:
                partidos += _fila(tr, dia, cfg, entidades)
            except (ValueError, AttributeError) as err:
                log.warning("Fila de futbolenlatv descartada (%s): %s", dia, err)
    if filas_vistas == 0:
        raise ErrorFuente("la página tiene cabeceras de día pero ninguna fila de partido")
    return partidos


def _fila(tr, dia: date, cfg: Config, entidades: list[Entidad]) -> list[Partido]:
    td_hora = tr.css_first("td.hora")
    nodo_local, nodo_visit = tr.css_first("td.local span[title]"), tr.css_first("td.visitante span[title]")
    if td_hora is None or nodo_local is None or nodo_visit is None:
        return []  # fila de sesión (`eventoUnaColumna`): no es un partido de nadie
    local, visitante = nodo_local.attributes["title"].strip(), nodo_visit.attributes["title"].strip()
    etiqueta = tr.css_first("td.detalles label")
    nombre_comp = (etiqueta.attributes.get("title") if etiqueta else None) or ""
    nodo_fase = tr.css_first("td.detalles span.ajusteDoslineas span[title]")
    fase_cruda = nodo_fase.attributes.get("title") if nodo_fase else None
    meta = tr.css_first("meta[itemprop=startDate]")
    canales = _titulos(tr.css("td.canales ul.listaCanales li"))
    hora = td_hora.text(strip=True)

    salida = []
    for ent in entidades:
        propio_local, propio_visit = ent.es_este(local), ent.es_este(visitante)
        if not (propio_local or propio_visit) or (propio_local and propio_visit):
            continue
        rival_crudo = visitante if propio_local else local
        if ent.excluido(nombre_comp, rival_crudo):
            continue
        comp = cfg.competicion_por_alias(ent.deporte, nombre_comp)
        clave = comp.clave if comp else (slug(nombre_comp) or "otra")
        nombre = comp.nombre if comp else (nombre_comp or "Otra competición")
        rival = (cfg.textos["rival_por_decidir"] if plano(rival_crudo) == "tbd"
                 else cfg.nombre_rival(rival_crudo))
        inicio, pd = _inicio(dia, hora, meta.attributes.get("content") if meta else None)
        es_local: bool | None = None if ent.deporte == "tennis" else propio_local
        salida.append(Partido(
            fuente=FUENTE, entidad=ent.id, deporte=ent.deporte, competicion_clave=clave, competicion=nombre,
            local=ent.nombre_equipo if propio_local else rival,
            visitante=rival if propio_local else ent.nombre_equipo,
            rival=rival, es_local=es_local, inicio_utc=inicio, fecha_local=dia,
            fase=cfg.traducir_fase(fase_cruda), hora_pd=pd,
            canal_real=_canal_real(cfg, canales), canales_raw=canales,
        ))
    return salida


@protegida(FUENTE)
def leer(cfg: Config, proveedor: Proveedor, ahora: datetime) -> ResultadoFuente:
    partidos: list[Partido] = []
    fallos: list[str] = []
    rutas = list(dict.fromkeys(r for e in cfg.entidades for r in e.paginas))
    for ruta in rutas:
        entidades = [e for e in cfg.entidades if ruta in e.paginas]
        try:
            partidos += interpretar(proveedor.texto(recurso(cfg, ruta)), cfg, entidades)
        except ErrorFuente as e:
            fallos.append(f"{ruta}: {e}")
    if fallos and not partidos:
        return [], EstadoFuente(ok=False, error="; ".join(fallos)[:300])
    if fallos:
        # Fallo parcial: se devuelven las páginas buenas y el estado queda en error.
        return partidos, EstadoFuente(ok=False, last_ok_utc=ahora, events=len(partidos), error="; ".join(fallos)[:300])
    return partidos, estado_ok(partidos, ahora)
