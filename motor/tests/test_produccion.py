"""Fase 3: caché por fuente con peticiones condicionales, caída simulada, validación y resumen."""
import json
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest

from motor import resumen, validar
from motor.__main__ import ejecutar, main
from motor.proveedor import ConFallos, ErrorFuente, ProveedorMuestras, ProveedorRed, Recurso, USER_AGENT

UTC = timezone.utc
AHORA = datetime(2026, 12, 8, 17, 0, tzinfo=UTC)
MUESTRAS = Path(__file__).parent / "muestras"
REC = Recurso("futbolenlatv", "https://ejemplo.test/pagina", "futbolenlatv/pagina.html")


def _red(handler, tmp_path, previa=None, falla=frozenset(), ahora=AHORA, **kw):
    cliente = httpx.Client(transport=httpx.MockTransport(handler), headers={"User-Agent": USER_AGENT})
    return ProveedorRed(pausa=0.0, cliente=cliente, cache_previa=previa, cache_nueva=tmp_path / "nueva",
                        falla=falla, ahora=ahora, **kw)


def test_guarda_el_cuerpo_y_las_cabeceras_en_la_cache(tmp_path):
    h = lambda req: httpx.Response(200, text="¡hola!", headers={"ETag": '"abc"', "Last-Modified": "Mon, 07 Dec 2026 10:00:00 GMT"})
    p = _red(h, tmp_path)
    assert p.texto(REC) == "¡hola!"
    assert (tmp_path / "nueva" / REC.muestra).read_text(encoding="utf-8") == "¡hola!"
    meta = json.loads((tmp_path / "nueva" / (REC.muestra + ".meta.json")).read_text())
    assert meta["etag"] == '"abc"' and meta["last_modified"].startswith("Mon, 07 Dec") and meta["fetched_utc"] == "2026-12-08T17:00:00Z"
    assert p.registro[0]["estado"] == "descargado"


def test_peticion_condicional_y_304_reutiliza_el_cuerpo(tmp_path):
    h1 = lambda req: httpx.Response(200, text="cuerpo", headers={"ETag": '"v1"', "Last-Modified": "Mon, 07 Dec 2026 10:00:00 GMT"})
    _red(h1, tmp_path / "a").texto(REC)
    vistas = []

    def h2(req):
        vistas.append((req.headers.get("if-none-match"), req.headers.get("if-modified-since")))
        return httpx.Response(304)

    p = _red(h2, tmp_path / "b", previa=tmp_path / "a" / "nueva", ahora=AHORA + timedelta(hours=3))
    assert p.texto(REC) == "cuerpo"
    assert vistas == [('"v1"', "Mon, 07 Dec 2026 10:00:00 GMT")]
    assert p.registro[0]["estado"] == "sin_cambios" and not p.degradadas
    meta = json.loads((tmp_path / "b" / "nueva" / (REC.muestra + ".meta.json")).read_text())
    assert meta["etag"] == '"v1"' and meta["fetched_utc"] == "2026-12-08T20:00:00Z"
    assert (tmp_path / "b" / "nueva" / REC.muestra).read_text() == "cuerpo"


def test_la_epg_comprimida_se_guarda_tal_cual(tmp_path):
    import gzip
    cuerpo = gzip.compress(b"<tv/>")
    rec = Recurso("epg_doblem", "https://ejemplo.test/guiatv.xml.gz", "epg/guiatv.xml.gz")
    p = _red(lambda req: httpx.Response(200, stream=httpx.ByteStream(cuerpo), headers={"ETag": '"g"'}), tmp_path)
    assert p.abrir(rec).read() == cuerpo
    assert (tmp_path / "nueva" / rec.muestra).read_bytes() == cuerpo


def _con_cache(tmp_path):
    _red(lambda req: httpx.Response(200, text="bueno"), tmp_path / "a").texto(REC)
    return tmp_path / "a" / "nueva"


def test_si_la_fuente_falla_se_reutiliza_el_ultimo_dato_bueno(tmp_path):
    previa = _con_cache(tmp_path)
    p = _red(lambda req: httpx.Response(503), tmp_path / "b", previa=previa, ahora=AHORA + timedelta(hours=5))
    assert p.texto(REC) == "bueno"
    (d,) = p.degradadas["futbolenlatv"]
    assert d["error"] == "HTTP 503" and d["fetched_utc"] == "2026-12-08T17:00:00Z"
    assert p.registro[0]["estado"] == "caché por fallo"
    # la caché vieja se arrastra a la nueva para la siguiente ejecución
    assert (tmp_path / "b" / "nueva" / REC.muestra).read_text() == "bueno"


def test_error_de_red_tambien_usa_la_cache(tmp_path):
    previa = _con_cache(tmp_path)

    def h(req):
        raise httpx.ConnectTimeout("tiempo agotado")

    assert _red(h, tmp_path / "b", previa=previa).texto(REC) == "bueno"


def test_caida_simulada_con_cache_y_sin_cache(tmp_path):
    previa = _con_cache(tmp_path)
    nunca = lambda req: pytest.fail("no debe pedir nada")
    p = _red(nunca, tmp_path / "b", previa=previa, falla=frozenset({"futbolenlatv"}))
    assert p.texto(REC) == "bueno" and "simulada" in p.degradadas["futbolenlatv"][0]["error"]
    with pytest.raises(ErrorFuente, match="simulada"):
        _red(nunca, tmp_path / "c", falla=frozenset({"futbolenlatv"})).texto(REC)


def test_sin_cache_el_fallo_es_error_de_fuente(tmp_path):
    with pytest.raises(ErrorFuente, match="HTTP 500"):
        _red(lambda req: httpx.Response(500), tmp_path).texto(REC)


def test_una_cache_demasiado_antigua_no_se_usa(tmp_path):
    previa = _con_cache(tmp_path)
    with pytest.raises(ErrorFuente):
        _red(lambda req: httpx.Response(503), tmp_path / "b", previa=previa, ahora=AHORA + timedelta(hours=100)).texto(REC)


def test_con_fallos_envuelve_las_muestras():
    p = ConFallos(ProveedorMuestras(MUESTRAS), frozenset({"euroliga"}))
    with pytest.raises(ErrorFuente, match="simulada"):
        p.texto(Recurso("euroliga", "https://x", "euroliga/games-BAS.json"))
    assert p.texto(Recurso("espn", "https://x", "espn/esp.1-86.json"))


# ---- CLI y estado de las fuentes -------------------------------------------------------------
def _cli(tmp_path, *extra, nombre="out"):
    salida = tmp_path / nombre
    codigo = main(["--sin-red", "--muestras", str(MUESTRAS), "--salida", str(salida), "--ahora", "2026-12-08T17:00:00Z", *extra])
    return codigo, salida


def test_la_caida_de_una_fuente_se_publica_igual_con_su_error(tmp_path):
    codigo, salida = _cli(tmp_path, "--falla", "futbolenlatv")
    assert codigo == 0
    agenda = json.loads((salida / "agenda.json").read_text(encoding="utf-8"))
    fel = agenda["sources"]["futbolenlatv"]
    assert fel["ok"] is False and "simulada" in fel["error"] and fel["events"] == 0
    assert agenda["sources"]["espn"]["ok"] and agenda["events"]
    assert validar.validar(salida / "agenda.json")[0] == []


def test_falla_fuente_por_variable_de_entorno(tmp_path, monkeypatch):
    monkeypatch.setenv("FALLA_FUENTE", "espn,euroliga")
    import importlib, motor.__main__ as m
    importlib.reload(m)  # el valor por defecto se lee al construir el parser
    salida = tmp_path / "o"
    assert m.main(["--sin-red", "--muestras", str(MUESTRAS), "--salida", str(salida), "--ahora", "2026-12-08T17:00:00Z"]) == 0
    src = json.loads((salida / "agenda.json").read_text())["sources"]
    assert not src["espn"]["ok"] and not src["euroliga"]["ok"] and src["futbolenlatv"]["ok"]


def test_si_cae_todo_no_se_escribe_nada(tmp_path):
    codigo, salida = _cli(tmp_path, "--falla", "futbolenlatv,espn,euroliga")
    assert codigo == 2 and not (salida / "agenda.json").exists()


def test_fuente_desconocida_en_falla_es_un_error_de_uso(tmp_path):
    with pytest.raises(SystemExit):
        _cli(tmp_path, "--falla", "inventada")


def test_con_toda_la_red_caida_pero_con_cache_no_se_publica(tmp_path, monkeypatch):
    """Todas las fuentes de calendario sirviendo caché por un fallo: se sale con 3 y no se toca la salida."""
    from motor import __main__ as m
    from motor.modelos import EstadoFuente
    estados = {n: EstadoFuente(ok=False, error="x") for n in ("futbolenlatv", "espn", "euroliga")}
    monkeypatch.setattr(m, "calcular", lambda *a, **k: ([], estados, []))
    assert ejecutar(ProveedorMuestras(MUESTRAS), tmp_path / "o", AHORA) == 3
    assert not (tmp_path / "o" / "agenda.json").exists()


def test_marcar_degradadas_pone_ok_false_con_la_fecha_del_ultimo_dato_bueno():
    from motor.__main__ import marcar_degradadas
    from motor.modelos import EstadoFuente

    class P:
        degradadas = {"espn": [{"recurso": "a", "error": "HTTP 503", "fetched_utc": "2026-12-08T14:17:00Z"},
                               {"recurso": "b", "error": "HTTP 503", "fetched_utc": "2026-12-08T11:17:00Z"}]}

    estados = {"espn": EstadoFuente(ok=True, events=5), "euroliga": EstadoFuente(ok=True)}
    marcar_degradadas(estados, P())
    assert not estados["espn"].ok and "HTTP 503" in estados["espn"].error and "2026-12-08T11:17:00Z" in estados["espn"].error
    assert estados["espn"].last_ok_utc == datetime(2026, 12, 8, 11, 17, tzinfo=UTC) and estados["espn"].events == 5
    assert estados["euroliga"].ok


# ---- validación y resumen ---------------------------------------------------------------------
def test_validar_acepta_la_salida_del_motor(tmp_path):
    _, salida = _cli(tmp_path)
    errores, avisos = validar.validar(salida / "agenda.json")
    assert errores == [] and avisos == []
    assert validar.main([str(salida / "agenda.json")]) == 0


def test_validar_rechaza_json_roto_o_vacio(tmp_path):
    _, salida = _cli(tmp_path)
    datos = json.loads((salida / "agenda.json").read_text(encoding="utf-8"))
    malo = tmp_path / "malo.json"
    malo.write_text("{no es json")
    assert validar.validar(malo)[0]
    datos["events"] = []
    malo.write_text(json.dumps(datos))
    assert any("eventos" in e for e in validar.validar(malo)[0])
    datos2 = json.loads((salida / "agenda.json").read_text(encoding="utf-8"))
    datos2["events"][0]["start_time_utc"] = "2026-12-08 17:00"
    malo.write_text(json.dumps(datos2))
    assert validar.validar(malo)[0]
    assert validar.main([str(malo)]) == 1


def test_el_resumen_lista_entidades_fuentes_y_discrepancias(tmp_path):
    _, salida = _cli(tmp_path, "--falla", "euroliga")
    md = resumen.generar(salida)
    for texto in ("### Eventos por entidad", "Real Madrid", "Baskonia", "Carlos Alcaraz", "euroliga | ERROR", "simulada",
                  "Discrepancias de hora", "Básquet Coruña - Baskonia", "marcada_estimada", "sin mapear"):
        assert texto in md, texto


def test_el_resumen_lista_las_etiquetas_sin_mapear(tmp_path):
    _, salida = _cli(tmp_path)
    ruta = salida / "agenda.json"
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    datos["sources"]["futbolenlatv"]["unmapped_labels"] = ["Canal Nuevo (M99)"]
    ruta.write_text(json.dumps(datos))
    assert "`Canal Nuevo (M99)`" in resumen.generar(salida)


def test_las_etiquetas_sin_mapear_llegan_a_sources(tmp_path, monkeypatch):
    from motor import config as cfg_mod
    cfg = cfg_mod.cargar()
    original = cfg.catalogo.clasificar
    monkeypatch.setattr(type(cfg.catalogo), "clasificar", lambda self, e: original("Etiqueta imposible") if e.startswith("M+ LALIGA (") else original(e))
    from motor.__main__ import calcular
    _, estados, _ = calcular(cfg, ProveedorMuestras(MUESTRAS), AHORA)
    assert estados["futbolenlatv"].unmapped_labels and "sin mapear" in estados["futbolenlatv"].aviso
