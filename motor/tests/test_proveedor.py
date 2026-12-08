import httpx
import pytest

from motor.proveedor import ErrorFuente, ProveedorMuestras, ProveedorRed, Recurso, USER_AGENT


def _red(handler, pausa=0.0):
    return ProveedorRed(pausa=pausa, cliente=httpx.Client(transport=httpx.MockTransport(handler), headers={"User-Agent": USER_AGENT}))


def test_descarga_con_user_agent_propio():
    vistos = []

    def handler(req):
        vistos.append(req.headers["user-agent"])
        return httpx.Response(200, text="hola")

    assert _red(handler).texto(Recurso("x", "https://ejemplo.test/a", "a")) == "hola"
    assert "AgendaDeportivaPersonal" in vistos[0] and "github.com/fleizar/agenda-deportiva" in vistos[0]


def test_http_distinto_de_200_es_error_de_fuente():
    with pytest.raises(ErrorFuente, match="HTTP 503"):
        _red(lambda req: httpx.Response(503)).texto(Recurso("x", "https://ejemplo.test/a", "a"))


def test_error_de_red_es_error_de_fuente():
    def handler(req):
        raise httpx.ConnectTimeout("tiempo agotado")

    with pytest.raises(ErrorFuente):
        _red(handler).texto(Recurso("x", "https://ejemplo.test/a", "a"))


def test_pausa_entre_peticiones_al_mismo_dominio(monkeypatch):
    esperas = []
    monkeypatch.setattr("motor.proveedor.time.sleep", lambda s: esperas.append(s))
    prov = _red(lambda req: httpx.Response(200, text="ok"), pausa=2.0)
    prov.texto(Recurso("x", "https://ejemplo.test/a", "a"))
    prov.texto(Recurso("x", "https://ejemplo.test/b", "b"))
    prov.texto(Recurso("x", "https://otro.test/c", "c"))
    assert len(esperas) == 1 and 0 < esperas[0] <= 2.0   # solo la segunda petición al mismo dominio espera


def test_muestra_inexistente(tmp_path):
    with pytest.raises(ErrorFuente):
        ProveedorMuestras(tmp_path).texto(Recurso("x", "https://x", "no/existe.json"))
