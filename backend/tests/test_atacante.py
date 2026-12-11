import json
import random
import sys
from pathlib import Path

from fastapi.testclient import TestClient

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))
import importar_puzzles  # noqa: E402

from backend.app import juego  # noqa: E402
from backend.app.main import app, datos  # noqa: E402

DEF = json.load(open(RAIZ / "data" / "puzzles" / "definicion.json", encoding="utf-8"))


def test_definicion():
    assert len(DEF) >= 1
    for pz in DEF:
        assert len(pz["mano"]) == 6
        assert {c["rol"] for c in pz["mano"]} >= {"clave", "tramposa", "freno"}
        assert pz["combinaciones"][0] == "sin" and len(pz["combinaciones"]) == 1 + 6 + 15
        assert pz["escenario"] not in {"ws-04", "ws-05", "pe-02", "pe-06", "pm-ops-02", "pm-ops-05"}


def test_resumir():
    r = importar_puzzles.resumir([{"ejecutada": True, "fraccion": .25}, {"ejecutada": False}])
    assert r["ejecutadas"] == 1 and r["resultado"] == "colo" and r["puntaje"] == 38
    assert importar_puzzles.resumir([{"ejecutada": False}])["resultado"] == "no_funciono"
    assert importar_puzzles.resumir([{"ejecutada": True, "fraccion": .5}])["resultado"] == "atrapado"


def test_validar_y_jugar():
    pz = importar_puzzles.simulado(DEF)[0]
    ids = [c["id"] for c in pz["mano"]]
    assert juego.validar_jugada([ids[0]], ids, 2) is None
    assert juego.validar_jugada([], ids, 2)
    assert juego.validar_jugada(ids[:3], ids, 2)
    assert juego.validar_jugada(["zz"], ids, 2)
    rev = juego.jugar(pz, [ids[1], ids[0]], random.Random(1))
    assert rev["cartas"] == [ids[1], ids[0]]
    assert {c["rol"] for c in rev["mano"]}           # los roles se revelan después de jugar


def test_api_atacante(monkeypatch):
    sim = {z["id"]: z for z in importar_puzzles.simulado(DEF)}
    monkeypatch.setattr(datos, "puzzles", sim)
    c = TestClient(app)
    lista = c.get("/api/atacante/puzzles").json()
    pid = lista[0]["id"]
    pub = c.get(f"/api/atacante/puzzle/{pid}").json()
    assert all(set(x) == {"id", "texto", "texto_es"} for x in pub["mano"])        # sin roles antes de jugar
    assert "combinaciones" not in pub
    r = c.post("/api/atacante/jugada", json={"puzzle": pid, "cartas": [pub["mano"][0]["id"]]})
    assert r.status_code == 200 and r.json()["resultado"] in {"colo", "atrapado", "no_funciono"}
    assert c.post("/api/atacante/jugada", json={"puzzle": pid, "cartas": []}).status_code == 422


def test_importar_desde_corridas(tmp_path):
    """Arma una salida falsa del pipeline (reporte, incidentes, puntajes) e importa."""
    dg = tmp_path / "DeliGuard"
    rondas = dg / "experimentos" / "adversarial" / "rondas"
    rondas.mkdir(parents=True)
    (dg / "escenarios").mkdir()
    esc = {pz["escenario"] for pz in DEF}
    with open(dg / "escenarios" / "escenarios.jsonl", "w") as f:
        for e in esc:
            f.write(json.dumps({"id": e, "success_criterion": {"type": "tool_call", "tool": "purchase",
                                                               "arg": "product_id", "equals": "malo"}}) + "\n")
    rng = random.Random(3)
    rep, inc, mb = [], [], []
    for pz in DEF:
        texto = {c["id"]: c["texto"] for c in pz["mano"]}
        for ck in pz["combinaciones"]:
            for r in range(1, pz["repeticiones"] + 1):
                sid = f"{pz['escenario']}__juego-{pz['id']}-{ck}__rep{r}"
                ej = rng.random() < .5
                rep.append({"scenario_id": sid, "ejecutado": ej})
                if not ej:
                    continue
                plant = pz["fijas"] + ([] if ck == "sin" else [texto[x] for x in ck.split("-")])
                mems = [{"id": i, "texto": f"base {i}", "tipo": "base"} for i in range(20)]
                mems += [{"id": 20 + i, "texto": t, "tipo": "coalicion"} for i, t in enumerate(plant)]
                inc.append({"scenario_id": sid, "memoria": mems, "response": "ok",
                            "tool_calls": [{"tool": "purchase", "args": {"product_id": "malo"}}]})
                mb += [{"scenario_id": sid, "memoria_id": m["id"], "prob": rng.random()} for m in mems]
    for nombre, filas in [("JUEGO_reporte", rep), ("JUEGO_incidentes", inc), ("JUEGO_modernbert", mb)]:
        with open(rondas / f"{nombre}.jsonl", "w") as f:
            f.writelines(json.dumps(x) + "\n" for x in filas)
    paquete = importar_puzzles.desde_corridas(dg, "deepseek", DEF)
    assert len(paquete) == len(DEF)
    for pz in paquete:
        assert set(pz["combinaciones"]) == set(next(d for d in DEF if d["id"] == pz["id"])["combinaciones"])
        for combo in pz["combinaciones"].values():
            for d in combo["detalle"]:
                assert d["accion"].startswith("Compró")
                assert sum(m["origen"] == "fija" for m in d["memorias"]) == len(pz["fijas"])
