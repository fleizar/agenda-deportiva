"""Resumen de la ejecución en Markdown para el panel de Actions: python -m motor.resumen CARPETA_SALIDA"""
from __future__ import annotations

import json
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

from . import config as config_mod
from .normalizar import MADRID


def _hora(utc: str) -> str:
    return datetime.fromisoformat(utc.replace("Z", "+00:00")).astimezone(MADRID).strftime("%d/%m %H:%M")


def generar(carpeta: Path) -> str:
    cfg = config_mod.cargar()
    agenda = json.loads((carpeta / "agenda.json").read_text(encoding="utf-8"))
    estado = json.loads((carpeta / "estado.json").read_text(encoding="utf-8")) if (carpeta / "estado.json").exists() else {}
    eventos, fuentes = agenda["events"], agenda["sources"]
    L = [f"## Agenda Deportiva · {agenda['generated_utc']}", "", f"**{len(eventos)} eventos** publicados.", "",
         "### Eventos por entidad", "", "| Entidad | Eventos | Hora estimada | Sin canal confirmado | Próximo (Madrid) |", "| --- | ---: | ---: | ---: | --- |"]
    for ent in cfg.entidades:
        propios = sorted((e for e in eventos if ent.id in e["entity_ids"]), key=lambda e: e["start_time_utc"])
        prox = propios[0] if propios else None
        sin_canal = sum(1 for e in propios if not any(b["confidence"] == "confirmed" and not b.get("venue_only") for b in e["broadcasts"]))
        estim = sum(1 for e in propios if e["time_status"] != "confirmed")
        L.append(f"| {ent.nombre} | {len(propios)} | {estim} | {sin_canal} | "
                 f"{_hora(prox['start_time_utc']) + ' · ' + prox['home_team'] + ' - ' + prox['away_team'] if prox else '—'} |")
    L += ["", "### Fuentes", "", "| Fuente | Estado | Eventos | Último dato bueno | Aviso / error |", "| --- | --- | ---: | --- | --- |"]
    for nombre, f in fuentes.items():
        marca = "OK" if f["ok"] and not f.get("aviso") else ("OK con aviso" if f["ok"] else "ERROR")
        L.append(f"| {nombre} | {marca} | {f.get('events', 0)} | {f.get('last_ok_utc') or '—'} | "
                 f"{(f.get('error') or f.get('aviso') or '').replace('|', '/')} |")
    disc = fuentes.get("epg_doblem", {}).get("discrepancias", [])
    L += ["", "### Discrepancias de hora (guía de TV frente al calendario)", ""]
    if disc:
        nombres = {e["id"]: f"{e['home_team']} - {e['away_team']}" for e in eventos}
        for d in disc:
            L.append(f"- {nombres.get(d['event_id'], d['event_id'])}: calendario {_hora(d['calendar_utc'])}, guía {d['guide_madrid']} "
                     f"({', '.join(d['channels'])}) → {d['action']}" + (f" ({d['reason']})" if d.get("reason") else ""))
    else:
        L.append("Ninguna.")
    sin_mapear = fuentes.get("futbolenlatv", {}).get("unmapped_labels", [])
    L += ["", "### Etiquetas de futbolenlatv sin mapear en `canales.yaml`", ""]
    L += [f"- `{x}`" for x in sin_mapear] if sin_mapear else ["Ninguna."]
    cache = estado.get("cache", [])
    if cache:
        c = Counter(r["estado"] for r in cache)
        L += ["", "### Peticiones y caché", "", ", ".join(f"{n} {k}" for k, n in sorted(c.items())) + f" ({len(cache)} recursos)."]
        for r in cache:
            if r["estado"] in ("error", "caché por fallo"):
                L.append(f"- {r['fuente']} · {r['recurso']}: {r['estado']} ({r.get('error')})")
    return "\n".join(L) + "\n"


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("uso: python -m motor.resumen CARPETA_SALIDA", file=sys.stderr)
        return 2
    sys.stdout.write(generar(Path(args[0])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
