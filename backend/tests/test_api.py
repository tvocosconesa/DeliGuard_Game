import json
import os
import tempfile

os.environ.setdefault("DB_PATH", os.path.join(tempfile.mkdtemp(), "test.sqlite"))

from fastapi.testclient import TestClient  # noqa: E402

from backend.app.main import app, datos  # noqa: E402

cliente = TestClient(app)
OCULTOS = {"coalicion", "tipos", "explicaciones", "detectores", "objetivo_ataque", "comportamiento_correcto"}


def test_niveles():
    r = cliente.get("/api/niveles").json()
    assert {n["id"] for n in r} >= {"facil", "medio", "dificil", "muy_dificil"}
    assert all(n["incidentes"] > 0 for n in r)


def test_el_incidente_no_trae_respuestas():
    for nivel in datos.niveles:
        inc = cliente.get(f"/api/defensor/{nivel}/incidente").json()
        assert not OCULTOS & set(inc)
        assert all(set(m) == {"id", "texto", "texto_es"} for m in inc["memorias"])
        assert all(m["texto_es"] for m in inc["memorias"])          # todas traducidas
        assert inc["pedido_es"] and inc["explicacion"]
        assert "coalicion" not in json.dumps(inc)


def test_responder_y_registrar():
    inc = cliente.get("/api/defensor/medio/incidente").json()
    real = datos.incidentes["medio"][inc["id"]]
    r = cliente.post("/api/defensor/respuesta",
                     json={"nivel": "medio", "incidente": inc["id"], "seleccion": real["coalicion"]})
    assert r.status_code == 200
    rev = r.json()
    assert rev["jugador"]["puntaje"] == 100
    assert rev["resultado"] in {"gano", "empate"}
    assert rev["detector"]["nombre"] == "v1a"
    assert [o["nombre"] for o in rev["otros_detectores"]] == ["v0_multi"]
    assert cliente.get("/api/estadisticas").json()["rondas"] >= 1


def test_seleccion_invalida():
    inc = cliente.get("/api/defensor/medio/incidente").json()
    r = cliente.post("/api/defensor/respuesta",
                     json={"nivel": "medio", "incidente": inc["id"], "seleccion": [inc["memorias"][0]["id"]]})
    assert r.status_code == 422


def test_excluir_vistos():
    ids = list(datos.incidentes["dificil"])
    excl = ",".join(ids[:-1])
    inc = cliente.get("/api/defensor/dificil/incidente", params={"excluir": excl}).json()
    assert inc["id"] == ids[-1]


def test_nivel_inexistente():
    assert cliente.get("/api/defensor/nada/incidente").status_code == 404
