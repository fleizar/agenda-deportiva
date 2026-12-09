import json
import shutil
from datetime import datetime, timezone

import pytest

from motor.__main__ import main
from motor.modelos import Agenda
from motor.tests.conftest import MUESTRAS


@pytest.fixture(scope="module")
def salida(tmp_path_factory):
    destino = tmp_path_factory.mktemp("dist")
    codigo = main(["--sin-red", "--muestras", str(MUESTRAS), "--salida", str(destino), "--ahora", "2026-12-08T17:00:00Z"])
    assert codigo == 0
    return destino


@pytest.fixture(scope="module")
def agenda(salida):
    return json.loads((salida / "agenda.json").read_text(encoding="utf-8"))


def test_contrato_json(agenda):
    assert agenda["schema_version"] == "1.2" and agenda["timezone"] == "Europe/Madrid"
    assert agenda["generated_utc"] == "2026-12-08T17:00:00Z"
    assert set(agenda["sources"]) == {"futbolenlatv", "espn", "euroliga", "epg_doblem", "clasif_laliga", "clasif_champions",
                                     "clasif_liga_endesa", "clasif_euroliga", "ranking_atp"}
    assert all(s["ok"] for s in agenda["sources"].values())
    assert set(agenda["tennis_status"]) == {"current_tournament", "next_tournament", "next_start"}
    Agenda.model_validate(agenda)  # el JSON cumple el modelo


def test_campos_de_cada_evento(agenda):
    for e in agenda["events"]:
        assert e["start_time_utc"].endswith("Z") and len(e["start_time_utc"]) == 20
        assert e["time_status"] in ("confirmed", "estimated", "tbd")
        assert e["entity_id"] == e["entity_ids"][0]
        assert e["id"].startswith("evt_")
        for b in e["broadcasts"]:
            assert b["confidence"] in ("confirmed", "probable", "estimated")
            assert b["scope"] in ("national", "regional") and b["sources"]


def test_proximos_partidos_de_las_cuatro_entidades(agenda):
    por_entidad = {}
    for e in agenda["events"]:
        for ent in e["entity_ids"]:
            por_entidad.setdefault(ent, []).append(e)
    assert set(por_entidad) == {"real_madrid", "alaves", "baskonia", "alcaraz"}
    assert all(len(v) >= 4 for v in por_entidad.values())


def test_ordenado_y_dentro_de_la_ventana(agenda):
    horas = [e["start_time_utc"] for e in agenda["events"]]
    assert horas == sorted(horas)
    ahora = datetime(2026, 12, 8, 17, 0, tzinfo=timezone.utc)
    for h in horas:
        d = datetime.fromisoformat(h.replace("Z", "+00:00"))
        assert -1 <= (d - ahora).days <= 120


def test_levante_alaves_es_13z(agenda):
    e = next(e for e in agenda["events"] if e["id"] == "evt_20261212_alaves_laliga_levante")
    assert e["start_time_utc"] == "2026-12-12T13:00:00Z" and e["time_status"] == "confirmed"


def test_arsenal_real_madrid_champions(agenda):
    e = next(e for e in agenda["events"] if e["id"] == "evt_20261209_real_madrid_champions_arsenal")
    assert e["start_time_utc"] == "2026-12-09T20:00:00Z"
    assert e["broadcasts"][0]["channel_name"] == "M+ Liga de Campeones"


def test_estado_json(salida):
    estado = json.loads((salida / "estado.json").read_text(encoding="utf-8"))
    assert estado["sources"]["espn"]["events"] == 51


def test_sin_red_exige_muestras(tmp_path, capsys):
    with pytest.raises(SystemExit):
        main(["--sin-red", "--salida", str(tmp_path)])


def test_una_fuente_caida_no_impide_publicar(tmp_path):
    parcial = tmp_path / "muestras"
    shutil.copytree(MUESTRAS, parcial)
    shutil.rmtree(parcial / "futbolenlatv")   # futbolenlatv «cae»
    salida = tmp_path / "dist"
    assert main(["--sin-red", "--muestras", str(parcial), "--salida", str(salida), "--ahora", "2026-12-08T17:00:00Z"]) == 0
    agenda = json.loads((salida / "agenda.json").read_text(encoding="utf-8"))
    assert agenda["sources"]["futbolenlatv"]["ok"] is False and agenda["sources"]["futbolenlatv"]["error"]
    assert agenda["sources"]["espn"]["ok"] and agenda["sources"]["euroliga"]["ok"]
    assert any(e["entity_id"] == "real_madrid" for e in agenda["events"])


def test_todas_las_fuentes_caidas_no_escribe(tmp_path):
    vacia = tmp_path / "vacia"
    vacia.mkdir()
    assert main(["--sin-red", "--muestras", str(vacia), "--salida", str(tmp_path / "dist"), "--ahora", "2026-12-08T17:00:00Z"]) == 2
    assert not (tmp_path / "dist" / "agenda.json").exists()
