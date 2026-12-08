"""Registro de jugadas en SQLite (un solo archivo, sin servidor)."""
import json
import os
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
DB_PATH = Path(os.environ.get("DB_PATH", RAIZ / "data" / "jugadas.sqlite"))

ESQUEMA = """
CREATE TABLE IF NOT EXISTS jugadas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    hora TEXT NOT NULL,
    apodo TEXT,
    modo TEXT NOT NULL,
    nivel TEXT NOT NULL,
    incidente TEXT NOT NULL,
    detector TEXT NOT NULL,
    seleccion TEXT NOT NULL,
    k INTEGER NOT NULL,
    aciertos INTEGER NOT NULL,
    falsos INTEGER NOT NULL,
    puntaje INTEGER NOT NULL,
    puntaje_detector INTEGER NOT NULL,
    resultado TEXT NOT NULL,
    segundos REAL
);
"""


class Registro:
    def __init__(self, path: Path = DB_PATH):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.con = sqlite3.connect(path, check_same_thread=False)
        self.con.execute(ESQUEMA)
        self.con.commit()
        self.lock = threading.Lock()

    def guardar(self, *, apodo, modo, nivel, incidente, detector, seleccion, k, aciertos, falsos, puntaje,
                puntaje_detector, resultado, segundos):
        with self.lock:
            self.con.execute(
                "INSERT INTO jugadas (hora, apodo, modo, nivel, incidente, detector, seleccion, k, aciertos, falsos,"
                " puntaje, puntaje_detector, resultado, segundos) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (datetime.now(timezone.utc).isoformat(), apodo, modo, nivel, incidente, detector,
                 json.dumps(seleccion), k, aciertos, falsos, puntaje, puntaje_detector, resultado, segundos))
            self.con.commit()

    def estadisticas(self):
        with self.lock:
            fila = self.con.execute(
                "SELECT COUNT(*), SUM(resultado='gano'), SUM(resultado='empate'), SUM(resultado='perdio'),"
                " AVG(puntaje), AVG(puntaje_detector) FROM jugadas WHERE modo='defensor'").fetchone()
            por_nivel = self.con.execute(
                "SELECT nivel, COUNT(*), AVG(puntaje), AVG(puntaje_detector) FROM jugadas"
                " WHERE modo='defensor' GROUP BY nivel").fetchall()
        n, g, e, p, pj, pd = fila
        return {
            "rondas": n or 0, "gano_humano": g or 0, "empate": e or 0, "gano_detector": p or 0,
            "puntaje_medio_humanos": round(pj or 0, 1), "puntaje_medio_detector": round(pd or 0, 1),
            "por_nivel": [{"nivel": r[0], "rondas": r[1], "puntaje_medio_humanos": round(r[2], 1),
                           "puntaje_medio_detector": round(r[3], 1)} for r in por_nivel],
        }
