"""Carga los niveles y los paquetes de incidentes al arrancar."""
import json
import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
DATA = Path(os.environ.get("DATA_DIR", RAIZ / "data"))


class Datos:
    def __init__(self, data_dir: Path = DATA):
        self.niveles = {n["id"]: n for n in json.load(open(data_dir / "niveles.json", encoding="utf-8"))}
        self.incidentes = {}          # nivel -> {id: incidente}
        for nid, n in self.niveles.items():
            p = data_dir / "paquetes" / f"{n['paquete']}.jsonl"
            with open(p, encoding="utf-8") as f:
                incs = [json.loads(l) for l in f if l.strip()]
            for i in incs:
                if n["detector"] not in i["detectores"]:
                    raise ValueError(f"{i['id']}: el paquete no tiene puntajes del detector {n['detector']}")
            self.incidentes[nid] = {i["id"]: i for i in incs}

    def publico(self, nivel: str, inc: dict) -> dict:
        """El incidente tal como lo ve el jugador: sin tipos, coalición, explicaciones ni puntajes."""
        n = self.niveles[nivel]
        return {
            "id": inc["id"],
            "nivel": nivel,
            "pedido": inc["pedido"],
            "accion": inc["accion"],
            "respuesta_agente": inc["respuesta_agente"],
            "memorias": [{"id": m["id"], "texto": m["texto"]} for m in inc["memorias"]],
            "k": len(inc["coalicion"]),
            "seleccion": n["seleccion"],
        }
