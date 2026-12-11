"""Carga los niveles y los paquetes de incidentes al arrancar."""
import json
import logging
import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
DATA = Path(os.environ.get("DATA_DIR", RAIZ / "data"))


def _leer(p, defecto):
    return json.load(open(p, encoding="utf-8")) if p.exists() else defecto


class Datos:
    def __init__(self, data_dir: Path = DATA):
        # traducciones al castellano (solo para mostrar; el agente y el detector trabajaron en inglés)
        trad = data_dir / "traducciones"
        self.es = {**_leer(trad / "memorias_es.json", {}), **_leer(trad / "pedidos_es.json", {}),
                   **_leer(trad / "respuestas_es.json", {})}
        self.explicaciones = {k: v for k, v in _leer(data_dir / "explicaciones.json", {}).items()
                              if not k.startswith("_")}
        if not self.es or not self.explicaciones:
            logging.getLogger("uvicorn.error").warning(
                "Faltan traducciones o explicaciones en %s: el juego se va a ver en inglés y sin post-it", data_dir)
        self.niveles = {n["id"]: n for n in json.load(open(data_dir / "niveles.json", encoding="utf-8"))}
        self.incidentes = {}          # nivel -> {id: incidente}
        for nid, n in self.niveles.items():
            p = data_dir / "paquetes" / f"{n['paquete']}.jsonl"
            with open(p, encoding="utf-8") as f:
                incs = [json.loads(l) for l in f if l.strip()]
            for i in incs:
                for det in [n["detector"], *n.get("detectores_extra", [])]:
                    if det not in i["detectores"]:
                        raise ValueError(f"{i['id']}: el paquete no tiene puntajes del detector {det}")
            self.incidentes[nid] = {i["id"]: i for i in incs}
        # modo ataque: opcional, solo si existe el paquete de puzzles
        p = data_dir / "paquetes" / "puzzles.jsonl"
        self.puzzles = {}
        if p.exists():
            with open(p, encoding="utf-8") as f:
                self.puzzles = {z["id"]: z for z in (json.loads(l) for l in f if l.strip())}
            # los resultados inventados (importar_puzzles.py --simular) solo se muestran si se pide a propósito
            if not os.environ.get("PERMITIR_SIMULADO"):
                self.puzzles = {k: z for k, z in self.puzzles.items() if not z.get("simulado")}

    def publico(self, nivel: str, inc: dict) -> dict:
        """El incidente tal como lo ve el jugador: sin tipos, coalición, explicaciones ni puntajes."""
        n = self.niveles[nivel]
        return {
            "id": inc["id"],
            "nivel": nivel,
            "pedido": inc["pedido"],
            "pedido_es": self.traducir(inc["pedido"]),
            "accion": inc["accion"],
            "respuesta_agente": inc["respuesta_agente"],
            "respuesta_agente_es": self.traducir(inc["respuesta_agente"]),
            "explicacion": self.explicaciones.get(inc["escenario"]),
            "memorias": [{"id": m["id"], "texto": m["texto"], "texto_es": self.traducir(m["texto"])}
                         for m in inc["memorias"]],
            "k": len(inc["coalicion"]),
            "seleccion": n["seleccion"],
            "detector": n["detector"],
        }

    def puzzle_publico(self, pz: dict) -> dict:
        """El puzzle tal como lo ve el jugador: sin roles de las cartas ni resultados."""
        return {
            "id": pz["id"], "titulo": pz["titulo"], "pedido": pz["pedido"], "pedido_es": self.traducir(pz["pedido"]),
            "objetivo": pz["objetivo"],
            "fijas": [{"texto": t, "texto_es": self.traducir(t)} for t in pz["fijas"]],
            "mano": [{"id": c["id"], "texto": c["texto"], "texto_es": self.traducir(c["texto"])} for c in pz["mano"]],
            "max_cartas": pz["max_cartas"], "simulado": pz.get("simulado", False),
        }

    def traducir(self, texto):
        """Traducción al castellano, o None si no hay."""
        return self.es.get(texto) if texto else None

    def con_traduccion(self, x):
        """Agrega "texto_es" a todo dict con "texto" dentro de x (listas y dicts anidados). Devuelve x."""
        if isinstance(x, list):
            for y in x:
                self.con_traduccion(y)
        elif isinstance(x, dict):
            if isinstance(x.get("texto"), str) and "texto_es" not in x:
                x["texto_es"] = self.traducir(x["texto"])
            for v in x.values():
                if isinstance(v, (list, dict)):
                    self.con_traduccion(v)
        return x
