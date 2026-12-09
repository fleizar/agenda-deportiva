"""Clasificaciones y ranking ATP (fase 4b), con recortes reales de ESPN, la Euroliga y Wikipedia."""
import json
from datetime import timedelta

import pytest

from motor.__main__ import main
from motor.cache import CacheFuentes
from motor.clasificar import aplicar_posiciones, buscar_fila
from motor.fuentes import clasificaciones as cl
from motor.modelos import Agenda
from motor.proveedor import ConFallos, ProveedorMuestras
from motor.tests.conftest import AHORA, MUESTRAS


def _tabla(cfg, proveedor, ahora, lector, *args):
    objetos, estado = lector(cfg, proveedor, ahora, *args)
    assert estado.ok, estado.error
    return objetos[0]


@pytest.fixture(scope="module")
def tablas(cfg, proveedor, ahora):
    return {
        "laliga": _tabla(cfg, proveedor, ahora, cl.leer_espn, "laliga"),
        "champions": _tabla(cfg, proveedor, ahora, cl.leer_espn, "champions"),
        "euroliga": _tabla(cfg, proveedor, ahora, cl.leer_euroliga),
        "liga_endesa": _tabla(cfg, proveedor, ahora, cl.leer_liga_endesa),
    }


def test_laliga_de_espn(tablas):
    t = tablas["laliga"]
    filas = t.groups[0].rows
    assert t.season == "2026-27" and t.sport == "football" and len(filas) == 20
    assert [f.position for f in filas] == list(range(1, 21))
    assert filas[0].team == "Barcelona" and filas[0].points == 45 and filas[0].played == 16 and filas[0].zone == "champions"
    assert next(f for f in filas if f.entity_id == "real_madrid").position == 2
    assert next(f for f in filas if f.entity_id == "alaves").position == 9
    assert filas[-1].zone == "descenso" and filas[-1].diff < 0
    assert {z.kind for z in t.zones} == {"alta", "media", "baja"}
    assert all(f.logo_url.startswith("https://") for f in filas)
    assert all(f.form == [] for f in filas)   # ninguna fuente da la forma


def test_champions_fase_liga_con_zonas(tablas):
    t = tablas["champions"]
    assert len(t.groups[0].rows) == 36
    assert {f.zone for f in t.groups[0].rows} == {"octavos", "playoff_cabeza", "playoff", "eliminado"}
    assert {z.id: z.kind for z in t.zones}["eliminado"] == "baja"


def test_euroliga_prueba_rondas_anteriores_si_la_actual_no_tiene_tabla(tablas):
    # A 8-dic la ronda 16 ya ha empezado pero su tabla es `[]`, y de la 15 no hay muestra: se usa la 14.
    t = tablas["euroliga"]
    assert t.note == "Tras la jornada 14" and t.season == "2026-27" and len(t.groups[0].rows) == 20
    bas = next(f for f in t.groups[0].rows if f.entity_id == "baskonia")
    assert (bas.position, bas.played) == (bas.position, bas.won + bas.lost) and bas.win_pct is not None
    assert t.groups[0].rows[0].zone == "playoff" and t.groups[0].rows[8].zone == "play_in"


def test_liga_endesa_de_wikipedia(tablas):
    t = tablas["liga_endesa"]
    filas = t.groups[0].rows
    assert len(filas) == 18 and filas[0].team == "Real Madrid" and filas[0].won == 11 and filas[0].lost == 0
    assert next(f for f in filas if f.entity_id == "baskonia").position == 4
    assert filas[0].entity_id is None   # el Real Madrid de baloncesto no es la entidad de fútbol
    assert filas[0].zone == "playoff" and filas[-1].zone == "descenso" and filas[9].zone is None


def test_ranking_atp_marca_a_alcaraz(cfg, proveedor, ahora):
    (r,), estado = cl.leer_atp(cfg, proveedor, ahora)
    assert estado.ok and len(r.rows) == 100
    alc = [f for f in r.rows if f.entity_id == "alcaraz"]
    assert len(alc) == 1 and alc[0].country == "ESP" and alc[0].points > 0 and alc[0].movement == 0
    assert r.rows[0].position == 1 and r.updated_utc.year == 2026


def test_deportivo_no_es_el_alaves_ni_viceversa(cfg, tablas):
    filas = tablas["laliga"].groups[0].rows
    assert buscar_fila(cfg, filas, "Alavés").entity_id == "alaves"
    assert buscar_fila(cfg, filas, "Deportivo Alavés").entity_id == "alaves"
    dep = buscar_fila(cfg, filas, "RC Deportivo")
    assert dep is not None and dep.entity_id is None and "Alav" not in dep.team


def test_el_real_madrid_de_baloncesto_no_se_confunde_con_el_de_futbol(cfg, tablas):
    filas = tablas["euroliga"].groups[0].rows
    f = buscar_fila(cfg, filas, "Real Madrid Baloncesto")
    assert f is not None and f.team.startswith("Real Madrid") and f.entity_id is None


# ---- integración con el motor ----------------------------------------------------------------------------
@pytest.fixture(scope="module")
def agenda(tmp_path_factory):
    salida = tmp_path_factory.mktemp("clas")
    assert main(["--sin-red", "--muestras", str(MUESTRAS), "--salida", str(salida), "--ahora", "2026-12-08T17:00:00Z"]) == 0
    return json.loads((salida / "agenda.json").read_text(encoding="utf-8"))


def test_contrato_12_incluye_tablas_y_ranking(agenda):
    Agenda.model_validate(agenda)
    assert [s["id"] for s in agenda["standings"]] == ["laliga", "champions", "liga_endesa", "euroliga"]
    assert agenda["atp_ranking"]["rows"][0]["position"] == 1
    assert all(agenda["sources"][n]["ok"] for n in ("clasif_laliga", "clasif_champions", "clasif_liga_endesa", "clasif_euroliga", "ranking_atp"))
    # las fechas viajan en UTC con Z
    assert all(s["updated_utc"].endswith("Z") for s in agenda["standings"])


def test_cada_partido_de_liga_lleva_la_posicion_de_los_dos_equipos(agenda):
    por_comp = {}
    for e in agenda["events"]:
        if e["competition_id"] in ("laliga", "liga_endesa", "euroliga", "champions"):
            por_comp.setdefault(e["competition_id"], []).append(e)
    assert set(por_comp) == {"laliga", "liga_endesa", "euroliga", "champions"}
    for comp, evs in por_comp.items():
        for e in evs:
            assert e["home_standing"] and e["away_standing"], (comp, e["home_team"], e["away_team"])
    ev = next(e for e in por_comp["laliga"] if e["home_team"] == "Real Madrid" and e["away_team"] == "Osasuna")
    assert ev["home_standing"]["position"] == 2 and ev["home_standing"]["points"] == 37 and ev["home_standing"]["form"] == []
    bas = next(e for e in por_comp["liga_endesa"] if e["home_team"] == "Baskonia")
    assert bas["home_standing"]["points"] is None and bas["home_standing"]["won"] is not None   # baloncesto: G-P


def test_copa_supercopa_y_exhibiciones_no_llevan_posicion(agenda):
    sin_tabla = [e for e in agenda["events"] if e["competition_id"] in ("copa_rey", "supercopa", "copa_acb") or e["sport"] == "tennis"]
    assert sin_tabla
    assert all(e["home_standing"] is None and e["away_standing"] is None for e in sin_tabla)


def test_fases_sin_tabla_no_se_clasifican(cfg, tablas):
    from motor.modelos import Evento
    base = dict(id="x", entity_id="real_madrid", entity_ids=["real_madrid"], sport="football", competition="Champions League",
                competition_id="champions", home_team="Real Madrid", away_team="Arsenal", start_time_utc=AHORA,
                time_status="confirmed", sources=["espn"], last_updated_utc=AHORA)
    liga, octavos = Evento(**base, stage="Fase liga"), Evento(**base, stage="Octavos de final")
    assert aplicar_posiciones(cfg, [liga, octavos], list(tablas.values())) == 2
    assert liga.home_standing.position == 2 and octavos.home_standing is None and octavos.away_standing is None


# ---- robustez: caídas, caché e intervalos ----------------------------------------------------------------
def _ejecutar(tmp_path, nombre, proveedor, previa=None, ahora=AHORA):
    from motor.__main__ import ejecutar
    salida = tmp_path / nombre
    return ejecutar(proveedor, salida, ahora, CacheFuentes(previa, salida / "cache", ahora)), salida


def test_si_cae_una_tabla_el_motor_sigue_y_las_demas_se_publican(tmp_path):
    codigo, salida = _ejecutar(tmp_path, "a", ConFallos(ProveedorMuestras(MUESTRAS), frozenset({"clasif_euroliga", "ranking_atp"})))
    assert codigo == 0
    a = json.loads((salida / "agenda.json").read_text(encoding="utf-8"))
    assert not a["sources"]["clasif_euroliga"]["ok"] and not a["sources"]["ranking_atp"]["ok"]
    assert [s["id"] for s in a["standings"]] == ["laliga", "champions", "liga_endesa"] and a["atp_ranking"] is None
    eu = next(e for e in a["events"] if e["competition_id"] == "euroliga")
    assert eu["home_standing"] is None and eu["away_standing"] is None


def test_una_tabla_que_cae_se_sirve_de_la_cache_y_queda_degradada(tmp_path):
    _, a = _ejecutar(tmp_path, "a", ProveedorMuestras(MUESTRAS))
    codigo, b = _ejecutar(tmp_path, "b", ConFallos(ProveedorMuestras(MUESTRAS), frozenset({"clasif_laliga"})),
                          previa=a / "cache", ahora=AHORA + timedelta(hours=7))
    assert codigo == 0
    ag = json.loads((b / "agenda.json").read_text(encoding="utf-8"))
    estado = ag["sources"]["clasif_laliga"]
    assert estado["ok"] is False and "caída simulada" in estado["error"] and estado["last_ok_utc"] == "2026-12-08T17:00:00Z"
    assert "laliga" in [s["id"] for s in ag["standings"]]


class _Cuenta(ProveedorMuestras):
    pedidos: list = []

    def texto(self, recurso):
        _Cuenta.pedidos.append(recurso.fuente)
        return super().texto(recurso)


def test_intervalos_minimos_tablas_6_h_y_atp_24_h(tmp_path):
    _Cuenta.pedidos = []
    _, a = _ejecutar(tmp_path, "a", _Cuenta(MUESTRAS))
    assert "clasif_laliga" in _Cuenta.pedidos and "ranking_atp" in _Cuenta.pedidos
    _Cuenta.pedidos = []
    _ejecutar(tmp_path, "b", _Cuenta(MUESTRAS), previa=a / "cache", ahora=AHORA + timedelta(hours=5, minutes=30))
    assert not [p for p in _Cuenta.pedidos if p.startswith("clasif_") or p == "ranking_atp"]
    _Cuenta.pedidos = []
    _, c = _ejecutar(tmp_path, "c", _Cuenta(MUESTRAS), previa=a / "cache", ahora=AHORA + timedelta(hours=6, minutes=1))
    assert "clasif_laliga" in _Cuenta.pedidos and "ranking_atp" not in _Cuenta.pedidos
    _Cuenta.pedidos = []
    _ejecutar(tmp_path, "d", _Cuenta(MUESTRAS), previa=a / "cache", ahora=AHORA + timedelta(hours=24, minutes=1))
    assert "ranking_atp" in _Cuenta.pedidos
