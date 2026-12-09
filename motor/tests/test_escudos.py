"""Escudos de respaldo (tarea 4c): `motor/config/escudos.yaml` rellena lo que ESPN y la Euroliga no traen."""
import json
from datetime import datetime, timezone

from motor.__main__ import main
from motor.escudos import buscar, completar_logos, indice
from motor.modelos import Evento
from motor.tests.conftest import MUESTRAS

AHORA = datetime(2026, 12, 8, 17, 0, tzinfo=timezone.utc)


def _agenda(tmp_path):
    assert main(["--sin-red", "--muestras", str(MUESTRAS), "--salida", str(tmp_path), "--ahora", "2026-12-08T17:00:00Z"]) == 0
    return json.loads((tmp_path / "agenda.json").read_text(encoding="utf-8"))


def test_el_yaml_es_coherente(cfg):
    equipos = cfg.escudos["escudos"]
    assert len(equipos) == 18
    vistos = set()
    for e in equipos:
        assert e["urls"] and all(u.startswith("https://") for u in e["urls"]), e["equipo"]
        assert len(set(e["urls"])) == len(e["urls"]), e["equipo"]
        for n in [e["equipo"], *e["alias"]]:
            clave = (e["deporte"], n.lower())
            assert clave not in vistos, f"nombre repetido: {n}"
            vistos.add(clave)


def test_alias_de_patrocinador_y_deporte(cfg):
    idx = indice(cfg)
    a = buscar(idx, "basketball", "Real Madrid Baloncesto")
    assert a and a == buscar(idx, "basketball", "Real Madrid")
    assert buscar(idx, "basketball", "Básquet Coruña") == buscar(idx, "basketball", "Leyma Coruña")
    assert buscar(idx, "basketball", "iLERNA Lleida") == buscar(idx, "basketball", "iLerna Lleida")
    assert buscar(idx, "football", "Real Madrid") is None   # no hay respaldo para el fútbol y no se mezcla con el baloncesto
    assert buscar(idx, "basketball", "Equipo Desconocido") is None


def test_no_pisa_el_logo_que_ya_trae_la_fuente(cfg):
    base = dict(id="x", entity_id="baskonia", entity_ids=["baskonia"], sport="basketball", competition="Liga Endesa",
                home_team="Baskonia", away_team="Unicaja Málaga", start_time_utc=AHORA, time_status="confirmed",
                sources=["futbolenlatv"], last_updated_utc=AHORA)
    con = Evento(**base, home_logo_url="https://ejemplo.test/oficial.png")
    sin = Evento(**base)
    assert completar_logos(cfg, [con, sin], []) == 3
    assert con.home_logo_url == "https://ejemplo.test/oficial.png" and con.away_logo_url.startswith("https://")
    assert sin.home_logo_url.startswith("https://") and sin.away_logo_url == con.away_logo_url


def test_las_18_filas_de_la_liga_endesa_y_los_partidos_acb_llevan_escudo(tmp_path):
    a = _agenda(tmp_path)
    tabla = next(s for s in a["standings"] if s["id"] == "liga_endesa")
    filas = tabla["groups"][0]["rows"]
    assert len(filas) == 18 and all(f["logo_url"].startswith("https://") for f in filas)
    acb = [e for e in a["events"] if e["competition_id"] in ("liga_endesa", "copa_acb")]
    assert acb
    assert all(e["home_logo_url"] and e["away_logo_url"] for e in acb)
    # el escudo de la Euroliga sigue mandando sobre el respaldo
    eu = [e for e in a["events"] if e["competition_id"] == "euroliga"]
    assert eu and all(e["home_logo_url"] and e["away_logo_url"] for e in eu)
