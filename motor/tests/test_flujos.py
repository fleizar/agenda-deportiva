"""Los flujos de GitHub son YAML válido y tienen la programación pedida."""
from pathlib import Path

import yaml

FLUJOS = Path(__file__).parents[2] / ".github" / "workflows"


def _flujo(nombre):
    datos = yaml.safe_load((FLUJOS / nombre).read_text(encoding="utf-8"))
    datos["on"] = datos.pop(True, datos.get("on"))  # YAML 1.1 lee `on` como True
    return datos


def test_motor_yml():
    f = _flujo("motor.yml")
    assert [c["cron"] for c in f["on"]["schedule"]] == ["17 5,8,11,14,17,20,23 * * *", "17 2 * * *"]
    assert "falla_fuente" in f["on"]["workflow_dispatch"]["inputs"]
    assert f["concurrency"] == {"group": "motor", "cancel-in-progress": False}
    job = f["jobs"]["motor"]
    assert "FALLA_FUENTE" in job["env"]
    pasos = " ".join(str(p.get("run", "")) + str(p.get("uses", "")) for p in job["steps"])
    for esperado in ("setup-python", "pytest", "python -m motor ", "motor.validar", "motor.resumen", "refs/heads/datos", "--force"):
        assert esperado in pasos, esperado
    py = next(p for p in job["steps"] if "setup-python" in p.get("uses", ""))
    assert py["with"]["python-version"] == "3.12" and py["with"]["cache"] == "pip"


def test_reactivar_yml():
    f = _flujo("reactivar.yml")
    assert f["on"]["schedule"][0]["cron"].split()[2:] == ["1", "*", "*"]  # una vez al mes
    assert f["permissions"]["actions"] == "write"
    assert "gh workflow enable motor.yml" in f["jobs"]["reactivar"]["steps"][0]["run"]


def test_los_pasos_de_publicacion_solo_tocan_la_rama_datos():
    texto = (FLUJOS / "motor.yml").read_text(encoding="utf-8")
    assert "HEAD:refs/heads/datos" in texto and "refs/heads/main" not in texto
