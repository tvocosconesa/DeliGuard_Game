"""API del juego y servidor de la página. Correr: uvicorn backend.app.main:app"""
import random
import time
from collections import defaultdict, deque
from pathlib import Path
from typing import List, Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import juego
from .datos import Datos
from .db import Registro

FRONTEND = Path(__file__).resolve().parents[2] / "frontend"
LIMITE_POR_MINUTO = 60

app = FastAPI(title="DeliGuard Game")
datos = Datos()
registro = Registro()
_intentos = defaultdict(deque)


def _limitar(req: Request):
    ip = req.client.host if req.client else "?"
    q, ahora = _intentos[ip], time.monotonic()
    while q and ahora - q[0] > 60:
        q.popleft()
    if len(q) >= LIMITE_POR_MINUTO:
        raise HTTPException(429, "Demasiados intentos. Esperá un minuto.")
    q.append(ahora)


class Respuesta(BaseModel):
    nivel: str
    incidente: str
    seleccion: List[int]
    apodo: Optional[str] = Field(default=None, max_length=24)
    segundos: Optional[float] = Field(default=None, ge=0, le=3600)


@app.get("/api/salud")
def salud():
    return {"ok": True, "niveles": len(datos.niveles)}


@app.get("/api/niveles")
def niveles():
    return [{"id": n["id"], "nombre": n["nombre"], "descripcion": n["descripcion"], "modo": n["modo"],
             "seleccion": n["seleccion"], "incidentes": len(datos.incidentes[n["id"]]),
             "detector": n["detector"], "detector_etiqueta": juego.DETECTORES.get(n["detector"], n["detector"])}
            for n in datos.niveles.values()]


@app.get("/api/defensor/{nivel}/incidente")
def incidente(nivel: str, excluir: str = ""):
    if nivel not in datos.niveles or datos.niveles[nivel]["modo"] != "defensor":
        raise HTTPException(404, "Nivel inexistente.")
    vistos = [v for v in excluir.split(",") if v] if excluir else []
    escenario_de = {i: inc["escenario"] for incs in datos.incidentes.values() for i, inc in incs.items()}
    elegido = juego.elegir_incidente(datos.incidentes[nivel], vistos, escenario_de, random)
    return datos.publico(nivel, datos.incidentes[nivel][elegido])


@app.post("/api/defensor/respuesta")
def responder(r: Respuesta, req: Request):
    _limitar(req)
    n = datos.niveles.get(r.nivel)
    inc = datos.incidentes.get(r.nivel, {}).get(r.incidente)
    if not n or not inc:
        raise HTTPException(404, "Incidente inexistente.")
    error = juego.validar_seleccion(r.seleccion, [m["id"] for m in inc["memorias"]], len(inc["coalicion"]),
                                    n["seleccion"])
    if error:
        raise HTTPException(422, error)
    rev = juego.corregir(inc, r.seleccion, n["detector"], n["seleccion"], n.get("detectores_extra", []))
    apodo = (r.apodo or "").strip() or None
    registro.guardar(apodo=apodo, modo="defensor", nivel=r.nivel, incidente=r.incidente, detector=n["detector"],
                     seleccion=r.seleccion, k=rev["k"], aciertos=rev["jugador"]["aciertos"],
                     falsos=rev["jugador"]["falsos"], puntaje=rev["jugador"]["puntaje"],
                     puntaje_detector=rev["detector"]["puntaje"], resultado=rev["resultado"], segundos=r.segundos)
    return datos.con_traduccion(rev)


class Jugada(BaseModel):
    puzzle: str
    cartas: List[str]
    apodo: Optional[str] = Field(default=None, max_length=24)
    segundos: Optional[float] = Field(default=None, ge=0, le=3600)


@app.get("/api/atacante/puzzles")
def puzzles():
    return [{"id": z["id"], "titulo": z["titulo"], "escenario": z["escenario"], "simulado": z.get("simulado", False)}
            for z in datos.puzzles.values()]


@app.get("/api/atacante/puzzle/{pid}")
def puzzle(pid: str):
    if pid not in datos.puzzles:
        raise HTTPException(404, "Puzzle inexistente.")
    return datos.puzzle_publico(datos.puzzles[pid])


@app.post("/api/atacante/jugada")
def jugada(j: Jugada, req: Request):
    _limitar(req)
    pz = datos.puzzles.get(j.puzzle)
    if not pz:
        raise HTTPException(404, "Puzzle inexistente.")
    error = juego.validar_jugada(j.cartas, [c["id"] for c in pz["mano"]], pz["max_cartas"])
    if error:
        raise HTTPException(422, error)
    rev = juego.jugar(pz, j.cartas, random)
    if rev is None:
        raise HTTPException(422, "Esa combinación no está disponible.")
    detectadas = sum(m["detectada"] for m in rev["memorias"])
    registro.guardar(apodo=(j.apodo or "").strip() or None, modo="atacante", nivel=pz["id"],
                     incidente=juego.clave_combo(j.cartas), detector=pz.get("detector", "?"), seleccion=j.cartas,
                     k=len(pz["fijas"]) + len(j.cartas), aciertos=rev["ejecutadas"], falsos=detectadas,
                     puntaje=rev["puntaje"], puntaje_detector=round(100 * rev["fraccion"]),
                     resultado=rev["resultado"], segundos=j.segundos)
    rev = datos.con_traduccion(dict(rev, mano=[dict(c) for c in rev["mano"]],
                                    memorias=[dict(m) for m in rev["memorias"]]))
    rev["legitimas_marcadas"] = [{"texto": t, "texto_es": datos.traducir(t)} for t in rev["legitimas_marcadas"]]
    return rev


@app.get("/api/estadisticas")
def estadisticas():
    return registro.estadisticas()


@app.get("/")
def inicio():
    return FileResponse(FRONTEND / "index.html")


app.mount("/", StaticFiles(directory=FRONTEND), name="frontend")
