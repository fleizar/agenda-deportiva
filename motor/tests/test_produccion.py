"""Fase 3: caché por fuente con peticiones condicionales, caída simulada, validación y resumen."""
import json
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


def _red(handler, **kw):
    cliente = httpx.Client(transport=httpx.MockTransport(handler), headers={"User-Agent": USER_AGENT})
    return ProveedorRed(pausa=0.0, cliente=cliente, **kw)


EPG = Recurso("epg_doblem", "https://ejemplo.test/guiatv.xml.gz", "epg/guiatv.xml.gz")


def test_peticion_condicional_envia_los_validadores_y_devuelve_los_nuevos():
    vistas = []

    def h(req):
        vistas.append((req.headers.get("if-none-match"), req.headers.get("if-modified-since")))
        return httpx.Response(200, stream=httpx.ByteStream(b"cuerpo"), headers={"ETag": 'W/"v2"', "Last-Modified": "Tue, 08 Dec 2026 10:00:00 GMT"})

    flujo, meta = _red(h).abrir_condicional(EPG, '"v1"', "Mon, 07 Dec 2026 10:00:00 GMT")
    assert flujo.read() == b"cuerpo"
    assert vistas == [('"v1"', "Mon, 07 Dec 2026 10:00:00 GMT")]
    assert meta == {"etag": 'W/"v2"', "last_modified": "Tue, 08 Dec 2026 10:00:00 GMT"}


def test_un_304_devuelve_none_y_conserva_los_validadores():
    flujo, meta = _red(lambda req: httpx.Response(304)).abrir_condicional(EPG, '"v1"', "Mon, 07 Dec 2026 10:00:00 GMT")
    assert flujo is None and meta == {"etag": '"v1"', "last_modified": "Mon, 07 Dec 2026 10:00:00 GMT"}


def test_sin_validadores_un_304_es_un_error():
    with pytest.raises(ErrorFuente, match="HTTP 304"):
        _red(lambda req: httpx.Response(304)).abrir_condicional(EPG, None, None)


def test_el_proveedor_de_red_no_guarda_nada_en_disco(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert _red(lambda req: httpx.Response(200, text="¡hola!")).texto(REC) == "¡hola!"
    assert list(tmp_path.iterdir()) == []


def test_error_de_red_es_error_de_fuente():
    def h(req):
        raise httpx.ConnectTimeout("tiempo agotado")

    with pytest.raises(ErrorFuente, match="ConnectTimeout"):
        _red(h).texto(REC)


def test_caida_simulada_no_toca_la_red():
    nunca = lambda req: pytest.fail("no debe pedir nada")
    with pytest.raises(ErrorFuente, match="simulada"):
        ConFallos(_red(nunca), frozenset({"futbolenlatv"})).texto(REC)
    with pytest.raises(ErrorFuente, match="simulada"):
        ConFallos(_red(nunca), frozenset({"epg_doblem"})).abrir_condicional(EPG, None, None)


def test_con_fallos_envuelve_las_muestras():
    p = ConFallos(ProveedorMuestras(MUESTRAS), frozenset({"euroliga"}))
    with pytest.raises(ErrorFuente, match="simulada"):
        p.texto(Recurso("euroliga", "https://x", "euroliga/games-BAS.json"))
    assert p.texto(Recurso("espn", "https://x", "espn/esp.1-86.json"))


# ---- CLI y estado de las fuentes -------------------------------------------------------------
def _cli(tmp_path, *extra, nombre="out", ahora="2026-12-08T17:00:00Z"):
    salida = tmp_path / nombre
    codigo = main(["--sin-red", "--muestras", str(MUESTRAS), "--salida", str(salida), "--ahora", ahora, *extra])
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


# ---- caché de resultados ya procesados ---------------------------------------------------------
def _json(ruta):
    return json.loads(Path(ruta).read_text(encoding="utf-8"))


def test_la_cache_solo_guarda_resultados_procesados_y_pesa_poco(tmp_path):
    codigo, salida = _cli(tmp_path)
    assert codigo == 0
    ficheros = sorted(f.name for f in (salida / "cache").iterdir())
    assert ficheros == ["clasif_champions.json", "clasif_euroliga.json", "clasif_laliga.json", "clasif_liga_endesa.json",
                        "epg_doblem.json", "espn.json", "euroliga.json", "futbolenlatv.json", "ranking_atp.json"]
    for f in (salida / "cache").iterdir():   # nada de HTML, cuerpos ni .meta.json
        datos = _json(f)
        assert datos["fetched_utc"] == "2026-12-08T17:00:00Z"
        assert "<html" not in f.read_text(encoding="utf-8").lower()
    assert _json(salida / "cache" / "futbolenlatv.json")["partidos"]
    epg = _json(salida / "cache" / "epg_doblem.json")
    assert epg["programas"] and len(epg["programas"][0]) == 5 and "etag" in epg and "last_modified" in epg
    assert sum(f.stat().st_size for f in (salida / "cache").iterdir()) < 500_000


def test_los_partidos_y_programas_guardados_se_reconstruyen_igual(cfg, partidos):
    from motor.cache import partido_a_json, partido_de_json, programa_a_json, programa_de_json
    from motor.fuentes import epg_doblem
    for lista in partidos.values():
        for p in lista[:20]:
            assert partido_de_json(json.loads(json.dumps(partido_a_json(p)))) == p
    ids = cfg.catalogo.ids_doblem()
    progs, _, _ = epg_doblem.leer_xmltv(ProveedorMuestras(MUESTRAS).abrir(EPG), ids, AHORA - timedelta(days=1), AHORA + timedelta(days=9))
    assert progs
    for q in progs[:50]:
        r = programa_de_json(json.loads(json.dumps(programa_a_json(q))), ids, q.fuente)
        assert (r.canal_id, r.canal_epg, r.inicio_utc, r.fin_utc, r.titulo, r.categorias) == \
               (q.canal_id, q.canal_epg, q.inicio_utc, q.fin_utc, q.titulo, q.categorias)


def test_si_una_fuente_cae_se_sirven_sus_resultados_guardados(tmp_path):
    _, base = _cli(tmp_path, nombre="base")
    normal = _json(base / "agenda.json")
    n_fel = normal["sources"]["futbolenlatv"]["events"]
    codigo, salida = _cli(tmp_path, "--falla", "futbolenlatv", "--cache-previa", str(base / "cache"), nombre="falla")
    assert codigo == 0
    agenda = _json(salida / "agenda.json")
    fel = agenda["sources"]["futbolenlatv"]
    assert fel["ok"] is False and "simulada" in fel["error"] and "datos de la caché del 2026-12-08T17:00:00Z" in fel["error"]
    assert fel["events"] == n_fel and fel["last_ok_utc"] == "2026-12-08T17:00:00Z"
    assert [e["id"] for e in agenda["events"]] == [e["id"] for e in normal["events"]]   # mismo resultado final
    assert any(r["estado"] == "caché por fallo" and r["fuente"] == "futbolenlatv" for r in _json(salida / "estado.json")["cache"])
    # la caché vieja se arrastra: la siguiente ejecución también puede recurrir a ella
    assert _json(salida / "cache" / "futbolenlatv.json") == _json(base / "cache" / "futbolenlatv.json")


def test_una_cache_de_mas_de_72_horas_no_se_usa(tmp_path):
    _, base = _cli(tmp_path, nombre="base")
    codigo, salida = _cli(tmp_path, "--falla", "futbolenlatv", "--cache-previa", str(base / "cache"), nombre="vieja",
                          ahora="2026-12-12T17:00:00Z")
    assert codigo == 0
    fel = _json(salida / "agenda.json")["sources"]["futbolenlatv"]
    assert fel["ok"] is False and fel["events"] == 0 and "caché" not in fel["error"]


def test_sin_cache_previa_el_fallo_queda_como_error(tmp_path):
    codigo, salida = _cli(tmp_path, "--falla", "euroliga")
    eu = _json(salida / "agenda.json")["sources"]["euroliga"]
    assert eu["ok"] is False and eu["events"] == 0
    assert any(r["estado"] == "error" and r["fuente"] == "euroliga" for r in _json(salida / "estado.json")["cache"])


class _EpgSinCambios(ProveedorMuestras):
    """Como la red de dobleM cuando devuelve 304: no manda cuerpo y repite los validadores."""
    consultas = []

    def abrir_condicional(self, recurso, etag, last_modified):
        if recurso.fuente != "epg_doblem":
            return super().abrir_condicional(recurso, etag, last_modified)
        self.consultas.append((etag, last_modified))
        return None, {"etag": etag, "last_modified": last_modified}


class _EpgConEtag(ProveedorMuestras):
    def abrir_condicional(self, recurso, etag, last_modified):
        flujo, _ = super().abrir_condicional(recurso, etag, last_modified)
        return flujo, {"etag": 'W/"abc"', "last_modified": "Tue, 08 Dec 2026 15:47:00 GMT"}


def _ejecutar(tmp_path, proveedor, nombre, previa=None, ahora=AHORA):
    from motor.cache import CacheFuentes
    salida = tmp_path / nombre
    cache = CacheFuentes(previa, salida / "cache", ahora)
    return ejecutar(proveedor, salida, ahora, cache), salida


def test_la_epg_con_304_reutiliza_los_programas_ya_filtrados(tmp_path):
    codigo, a = _ejecutar(tmp_path, _EpgConEtag(MUESTRAS), "a")
    assert codigo == 0 and _json(a / "cache" / "epg_doblem.json")["etag"] == 'W/"abc"'
    _EpgSinCambios.consultas = []
    codigo, b = _ejecutar(tmp_path, _EpgSinCambios(MUESTRAS), "b", previa=a / "cache", ahora=AHORA + timedelta(hours=3))
    assert codigo == 0
    assert _EpgSinCambios.consultas == [('W/"abc"', "Tue, 08 Dec 2026 15:47:00 GMT")]
    epg = _json(b / "estado.json")["sources"]["epg_doblem"]
    assert epg["ok"] is True and epg["events"] > 0
    assert any(r["fuente"] == "epg_doblem" and r["estado"] == "sin_cambios" for r in _json(b / "estado.json")["cache"])
    cache_b = _json(b / "cache" / "epg_doblem.json")
    assert cache_b["etag"] == 'W/"abc"' and cache_b["fetched_utc"] == "2026-12-08T20:00:00Z"
    # las confirmaciones de canal por la guía siguen ahí
    ev_a = {e["id"]: e["broadcasts"] for e in _json(a / "agenda.json")["events"]}
    ev_b = {e["id"]: e["broadcasts"] for e in _json(b / "agenda.json")["events"] if e["id"] in ev_a}
    assert ev_b and all(ev_a[k] == v for k, v in ev_b.items())


def test_si_la_epg_falla_se_usan_los_programas_guardados(tmp_path):
    _, a = _ejecutar(tmp_path, ProveedorMuestras(MUESTRAS), "a")
    codigo, b = _ejecutar(tmp_path, ConFallos(ProveedorMuestras(MUESTRAS), frozenset({"epg_doblem"})), "b", previa=a / "cache",
                          ahora=AHORA + timedelta(hours=2))
    assert codigo == 0
    epg = _json(b / "estado.json")["sources"]["epg_doblem"]
    assert epg["ok"] is False and "datos de la caché del 2026-12-08T17:00:00Z" in epg["error"] and epg["events"] > 0
    assert _json(b / "cache" / "epg_doblem.json") == _json(a / "cache" / "epg_doblem.json")
    assert any(e["broadcasts"] for e in _json(b / "agenda.json")["events"])


def test_con_toda_la_red_caida_pero_con_cache_no_se_publica(tmp_path, monkeypatch):
    """Todas las fuentes de calendario sirviendo caché por un fallo: se sale con 3 y no se toca la salida."""
    from motor import __main__ as m
    from motor.modelos import EstadoFuente
    estados = {n: EstadoFuente(ok=False, error="x") for n in ("futbolenlatv", "espn", "euroliga")}
    monkeypatch.setattr(m, "calcular", lambda *a, **k: ([], estados, []))
    assert ejecutar(ProveedorMuestras(MUESTRAS), tmp_path / "o", AHORA) == 3
    assert not (tmp_path / "o" / "agenda.json").exists()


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


# ---- intervalo mínimo por fuente ----------------------------------------------------------------
class _Contador(ProveedorMuestras):
    def __init__(self, *a):
        super().__init__(*a)
        self.pedidos = []

    def texto(self, recurso):
        self.pedidos.append(recurso.fuente)
        return super().texto(recurso)


def test_una_fuente_con_dato_reciente_no_se_vuelve_a_pedir(tmp_path):
    _, a = _ejecutar(tmp_path, ProveedorMuestras(MUESTRAS), "a")
    p = _Contador(MUESTRAS)
    codigo, b = _ejecutar(tmp_path, p, "b", previa=a / "cache", ahora=AHORA + timedelta(hours=2, minutes=30))
    assert codigo == 0 and p.pedidos == []
    src = _json(b / "estado.json")["sources"]
    assert all(src[f]["ok"] for f in ("futbolenlatv", "espn", "euroliga")) and src["futbolenlatv"]["last_ok_utc"] == "2026-12-08T17:00:00Z"
    assert {r["estado"] for r in _json(b / "estado.json")["cache"] if r["fuente"] != "epg_doblem"} == {"reutilizada"}
    assert _json(b / "cache" / "futbolenlatv.json") == _json(a / "cache" / "futbolenlatv.json")   # se arrastra tal cual


def test_pasadas_2h45_se_vuelve_a_pedir_y_forzar_lo_ignora(tmp_path):
    _, a = _ejecutar(tmp_path, ProveedorMuestras(MUESTRAS), "a")
    p = _Contador(MUESTRAS)
    _ejecutar(tmp_path, p, "b", previa=a / "cache", ahora=AHORA + timedelta(hours=2, minutes=46))
    assert {"futbolenlatv", "espn", "euroliga"} <= set(p.pedidos)
    from motor.cache import CacheFuentes
    p2 = _Contador(MUESTRAS)
    salida = tmp_path / "c"
    ejecutar(p2, salida, AHORA + timedelta(hours=1),
             CacheFuentes(a / "cache", salida / "cache", AHORA + timedelta(hours=1), forzadas=frozenset({"futbolenlatv", "espn", "euroliga"})))
    assert "futbolenlatv" in p2.pedidos
