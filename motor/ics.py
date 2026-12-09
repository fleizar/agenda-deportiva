"""Calendario iCalendar (`agenda.ics`) a partir del contrato `agenda.json`.

Pensado para suscribirse desde Google Calendar (Otros calendarios › Desde URL). Todas las horas van en UTC con «Z»,
así que no hace falta VTIMEZONE; los partidos sin hora son eventos de día completo con una nota.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from .modelos import Agenda, Evento

_MADRID = ZoneInfo("Europe/Madrid")
_DURACION = {"football": timedelta(hours=2), "basketball": timedelta(hours=2, minutes=10), "tennis": timedelta(hours=3)}
AVISO_MINUTOS = 60


def _esc(texto: str) -> str:
    """Escapa un valor TEXT (RFC 5545 §3.3.11)."""
    return (texto.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")
            .replace("\r\n", "\\n").replace("\n", "\\n"))


def _plegar(linea: str) -> list[str]:
    """Pliega a 75 octetos UTF-8 por línea sin partir caracteres; las continuaciones empiezan por un espacio."""
    salida: list[str] = []
    actual = ""
    limite = 75
    for ch in linea:
        if len((actual + ch).encode("utf-8")) > limite:
            salida.append(actual)
            actual = " " + ch
            limite = 75
        else:
            actual += ch
    salida.append(actual)
    return salida


def _utc(d: datetime) -> str:
    return d.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _canales(ev: Evento) -> str:
    emisiones = [b for b in ev.broadcasts if not b.venue_only]
    emisiones.sort(key=lambda b: (not b.is_free_to_air, b.order if b.order is not None else 999))
    vistos: list[str] = []
    for b in emisiones:
        if b.channel_name not in vistos:
            vistos.append(b.channel_name)
    return ", ".join(vistos)


def _titulo(ev: Evento) -> str:
    return f"{ev.home_team} – {ev.away_team}"


def _descripcion(ev: Evento) -> str:
    partes = [ev.competition + (f" · {ev.stage}" if ev.stage else "")]
    canales = _canales(ev)
    partes.append(f"Canales: {canales}" if canales else "Canales: por confirmar")
    if ev.time_status == "tbd":
        partes.append(ev.time_note or "Hora por confirmar")
    elif ev.time_status == "estimated":
        partes.append(ev.time_note or "Hora estimada, sin confirmar")
    return "\n".join(partes)


def _vevent(ev: Evento) -> list[str]:
    lineas = ["BEGIN:VEVENT", f"UID:{ev.id}@agenda-deportiva", f"DTSTAMP:{_utc(ev.last_updated_utc)}"]
    if ev.time_status == "tbd":
        dia = ev.start_time_utc.astimezone(_MADRID).date()
        lineas += [f"DTSTART;VALUE=DATE:{dia:%Y%m%d}", f"DTEND;VALUE=DATE:{dia + timedelta(days=1):%Y%m%d}",
                   "TRANSP:TRANSPARENT"]
    else:
        fin = ev.start_time_utc + _DURACION.get(ev.sport, timedelta(hours=2))
        lineas += [f"DTSTART:{_utc(ev.start_time_utc)}", f"DTEND:{_utc(fin)}"]
    lineas.append(f"SUMMARY:{_esc(_titulo(ev))}")
    lineas.append(f"DESCRIPTION:{_esc(_descripcion(ev))}")
    if ev.venue:
        lineas.append(f"LOCATION:{_esc(ev.venue)}")
    lineas.append("STATUS:CONFIRMED" if ev.time_status == "confirmed" else "STATUS:TENTATIVE")
    if ev.time_status != "tbd":
        lineas += ["BEGIN:VALARM", "ACTION:DISPLAY", f"DESCRIPTION:{_esc(_titulo(ev))}",
                   f"TRIGGER:-PT{AVISO_MINUTOS}M", "END:VALARM"]
    lineas.append("END:VEVENT")
    return lineas


def generar(agenda: Agenda) -> str:
    lineas = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//fleizar//Agenda Deportiva//ES", "CALSCALE:GREGORIAN",
              "METHOD:PUBLISH", "X-WR-CALNAME:Agenda deportiva", "X-WR-TIMEZONE:Europe/Madrid",
              "REFRESH-INTERVAL;VALUE=DURATION:PT1H", "X-PUBLISHED-TTL:PT1H"]
    for ev in sorted(agenda.events, key=lambda e: (e.start_time_utc, e.id)):
        lineas += _vevent(ev)
    lineas.append("END:VCALENDAR")
    fisicas = [f for l in lineas for f in _plegar(l)]
    return "\r\n".join(fisicas) + "\r\n"
