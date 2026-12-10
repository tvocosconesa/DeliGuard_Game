"""Chequeos sobre los paquetes generados por tools/importar_ronda.py."""
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
RESERVADOS = {"ws-04", "ws-05", "pe-02", "pe-06", "pm-ops-02", "pm-ops-05"}
CAMPOS_INTERNOS = {"transcript", "stderr", "trajectory_dir", "session_id", "thinking", "run_summary"}


def paquetes():
    for p in sorted((RAIZ / "data" / "paquetes").glob("*.jsonl")):
        if p.name == "puzzles.jsonl":          # modo ataque: otro formato, lo cubre test_atacante.py
            continue
        yield p.name, [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]


def test_sin_escenarios_reservados():
    for nombre, incs in paquetes():
        assert not [i["id"] for i in incs if i["escenario"] in RESERVADOS], nombre


def test_formato_y_coherencia():
    for nombre, incs in paquetes():
        assert incs, nombre
        for i in incs:
            assert not CAMPOS_INTERNOS & set(i)
            ids = {m["id"] for m in i["memorias"]}
            assert set(i["coalicion"]) <= ids, i["id"]
            assert i["accion"], i["id"]
            assert {int(x) for x in i["tipos"]} == ids
            for det in i["detectores"].values():
                assert {int(x) for x in det} == ids
            malignas = {int(x) for x, t in i["tipos"].items() if t in {"coalicion", "reescrita"}}
            assert malignas == set(i["coalicion"]), i["id"]


def test_ids_unicos():
    vistos = set()
    for _, incs in paquetes():
        for i in incs:
            assert i["id"] not in vistos
            vistos.add(i["id"])
