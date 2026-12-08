"""Validación del `agenda.json` antes de publicarlo: python -m motor.validar dist/agenda.json

Sale con código 1 si el JSON no cumple el contrato. Los avisos (una entidad sin partidos, etc.) no lo impiden.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from pydantic import ValidationError

from . import config as config_mod
from .modelos import Agenda

_UTC = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")


def validar(ruta: Path) -> tuple[list[str], list[str]]:
    """Devuelve (errores, avisos)."""
    errores: list[str] = []
    avisos: list[str] = []
    try:
        datos = json.loads(Path(ruta).read_text(encoding="utf-8"))
        agenda = Agenda.model_validate(datos)
    except (OSError, ValueError, ValidationError) as e:
        return [f"agenda.json no cumple el contrato: {str(e)[:500]}"], avisos
    if not agenda.schema_version.startswith("1."):
        errores.append(f"schema_version inesperada: {agenda.schema_version}")
    if not agenda.events:
        errores.append("agenda.json no contiene eventos")
    if not _UTC.match(datos["generated_utc"]):
        errores.append("generated_utc no está en UTC con «Z»")
    ids = [e.id for e in agenda.events]
    if len(ids) != len(set(ids)):
        errores.append("hay ids de evento repetidos")
    for e in datos["events"]:
        if not _UTC.match(e["start_time_utc"]):
            errores.append(f"{e['id']}: start_time_utc no está en UTC con «Z»")
        if e["time_status"] == "estimated" and not e.get("time_note"):
            avisos.append(f"{e['id']}: hora estimada sin nota")
    cfg = config_mod.cargar()
    con_partidos = {i for e in agenda.events for i in e.entity_ids}
    for ent in cfg.entidades:
        if ent.id not in con_partidos:
            avisos.append(f"la entidad {ent.id} no tiene ningún partido")
    if not any(s.ok for s in agenda.sources.values()):
        errores.append("ninguna fuente está en estado ok")
    return errores, avisos


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("uso: python -m motor.validar RUTA/agenda.json", file=sys.stderr)
        return 2
    errores, avisos = validar(Path(args[0]))
    for a in avisos:
        print(f"AVISO: {a}")
    for e in errores:
        print(f"ERROR: {e}", file=sys.stderr)
    if not errores:
        print("agenda.json válido")
    return 1 if errores else 0


if __name__ == "__main__":
    sys.exit(main())
