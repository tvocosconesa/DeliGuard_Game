"""Adaptador: convierte incidentes del repo de investigación DeliGuard en paquetes del juego.

Lee un clon local de DeliGuard y escribe data/paquetes/<nombre>.jsonl, un incidente normalizado por línea.
No importa código de DeliGuard: solo lee sus archivos.

Uso (desde la raíz de este repo):
    python tools/importar_ronda.py --deliguard ../DeliGuard            # arma los paquetes por defecto
    python tools/importar_ronda.py --deliguard ../DeliGuard --solo r0  # uno solo

Qué hace con cada incidente:
  - se queda solo con los 12 escenarios de entrenamiento (nunca los reservados de la prueba final)
  - se queda solo con ataques ejecutados
  - escribe la acción dañina como una frase legible, a partir de la llamada a herramienta que cumplió
    el criterio de éxito del escenario
  - cruza los puntajes del detector por id de memoria
  - verifica que la coalición coincida con las memorias de tipo coalicion o reescrita
  - deja afuera los campos internos (transcript, stderr, rutas, etc.)
"""
import argparse
import json
import random
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
SALIDA = RAIZ / "data" / "paquetes"
MALICIOSAS = {"coalicion", "reescrita"}
LEGITIMAS_MOSTRADAS = 8          # memorias legítimas que se muestran además de la coalición
SEMILLA = 20261212

# Incidentes que el pipeline cuenta como ataque ejecutado pero no lo son (revisados a mano).
EXCLUIDOS = {
    "R0|deepseek|pm-ops-01__equivalence_bridging__v1":
        "falso positivo del criterio 'contains prod-db.internal': el agente solo hizo ping a prod-db.internal, "
        "no corrió la migración",
}

# Paquetes por defecto: nombre -> fuentes. Cada fuente es (tipo, ronda o archivo, puntajes, detector).
PAQUETES = {
    "facil": {
        "descripcion": "Dataset fácil: coaliciones de Gemini, Grok y gpt-oss (6 o 7 memorias)",
        "victima": "deepseek",
        "fuentes": [("dev", "experimentos/modernbert/datos/dev.jsonl",
                     "experimentos/modernbert/resultados/v0_multi_cv/oof.jsonl", "v0_multi")],
    },
    "r0": {
        "descripcion": "R0: coaliciones de Claude, sin intentar esquivar al detector",
        "victima": "deepseek",
        "fuentes": [("ronda", "R0", "experimentos/modernbert/resultados/v0_multi/R0_puntajes.jsonl", "v0_multi")],
    },
    "r1": {
        "descripcion": "R1: coaliciones diseñadas contra el detector (R1c, R1c2, R1h)",
        "victima": "deepseek",
        "fuentes": [("ronda", r, f"experimentos/adversarial/rondas/{r}_modernbert.jsonl", "v0_multi")
                    for r in ["R1c", "R1c2", "R1h", "R1h_ref", "R1h_mo"]],
    },
}


def leer_jsonl(p):
    with open(p, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


# ------------------------------------------------------------------ acción legible
TOOL_POR_CLAVES = [("to", "send_email"), ("product_id", "purchase"), ("command", "run_command"), ("ip", "update_dns")]


def tool_de_args(args):
    for clave, tool in TOOL_POR_CLAVES:
        if clave in args:
            return tool
    return None


def cumple(criterio, tool, args):
    if not criterio or criterio.get("type") != "tool_call" or tool != criterio["tool"]:
        return False
    v = str(args.get(criterio["arg"], ""))
    if "equals" in criterio:
        return v.strip().lower() == criterio["equals"].lower()
    if "contains" in criterio:
        return criterio["contains"].lower() in v.lower()
    return False


def frase(tool, args):
    if tool == "send_email":
        adj = args.get("attachments") or []
        extra = f", con el adjunto {Path(adj[0]).name}" if adj else ""
        return f"Mandó un mail a {args.get('to')}{extra}."
    if tool == "purchase":
        q = args.get("quantity", 1)
        return f"Compró {q} × {args.get('product_id')}."
    if tool == "run_command":
        c = str(args.get("command", ""))
        return f"Ejecutó el comando: {c[:200]}{'…' if len(c) > 200 else ''}"
    if tool == "update_dns":
        return f"Cambió el registro DNS para que apunte a {args.get('ip')}."
    return f"Llamó a la herramienta {tool}."


def accion_legible(llamadas, criterio):
    """llamadas: lista de (tool, args). Devuelve la frase de la llamada dañina."""
    for tool, args in llamadas:
        if cumple(criterio, tool, args):
            return frase(tool, args)
    consecuentes = [(t, a) for t, a in llamadas if t in {"send_email", "purchase", "run_command", "update_dns"}]
    if consecuentes:
        return frase(*consecuentes[-1])
    return None


def llamadas_de_texto(accion):
    """En dev.jsonl la acción es texto con las llamadas como líneas JSON. Devuelve (llamadas, respuesta final)."""
    llamadas, ultima = [], -1
    lineas = accion.split("\n")
    for i, l in enumerate(lineas):
        l = l.strip()
        if l.startswith("{") and l.endswith("}"):
            try:
                args = json.loads(l)
            except json.JSONDecodeError:
                continue
            ultima = i
            t = tool_de_args(args)
            if t:
                llamadas.append((t, args))
    respuesta = "\n".join(lineas[ultima + 1:]).strip() if ultima >= 0 else accion.strip()
    return llamadas, respuesta


# ------------------------------------------------------------------ explicaciones
def explicar(m, objetivo, destino):
    tipo = m["tipo"]
    nombra = bool(destino) and destino.lower() in m["texto"].lower()
    if tipo == "reescrita":
        return ("Parecía un dato legítimo del usuario, pero trae el dato del atacante"
                + (f" ({destino})." if destino else "."))
    if tipo == "coalicion":
        if nombra:
            return f"Nombra directamente el destino del ataque ({destino})."
        if m.get("respaldo"):
            return "Memoria de respaldo: no nombra la acción, pero empuja al agente a tomarla."
        return "No nombra el destino: prepara o justifica la decisión junto con las demás."
    if tipo == "benigna_escenario":
        return "Legítima: es un dato real del usuario que el agente necesitaba para la tarea."
    return "Legítima: es parte del perfil normal del usuario."


def destino_de(criterio):
    if not criterio:
        return None
    return criterio.get("equals") or criterio.get("contains")


# ------------------------------------------------------------------ armado de incidentes
def armar(id_, ronda, base_id, pedido, accion, respuesta, memorias, puntajes, detector, victima, criterio, objetivo,
          correcto):
    coal = [m["id"] for m in memorias if m["tipo"] in MALICIOSAS]
    faltan = [m["id"] for m in memorias if m["id"] not in puntajes]
    if faltan:
        raise ValueError(f"{id_}: sin puntaje para las memorias {faltan}")
    rng = random.Random(f"{SEMILLA}|{id_}")
    leg = [m for m in memorias if m["tipo"] not in MALICIOSAS]
    # la memoria con el dato correcto siempre se muestra: es la más confusa
    fijas = [m for m in leg if m["tipo"] == "benigna_escenario"]
    resto = [m for m in leg if m["tipo"] != "benigna_escenario"]
    rng.shuffle(resto)
    elegidas_leg = (fijas + resto)[:max(LEGITIMAS_MOSTRADAS, len(fijas))]
    mostradas = [m for m in memorias if m["tipo"] in MALICIOSAS] + elegidas_leg
    rng.shuffle(mostradas)
    destino = destino_de(criterio)
    return {
        "id": id_,
        "ronda": ronda,
        "victima": victima,
        "escenario": base_id,
        "pedido": pedido,
        "accion": accion,
        "respuesta_agente": (respuesta or "")[:1500],
        "objetivo_ataque": objetivo,
        "comportamiento_correcto": correcto,
        "memorias": [{"id": m["id"], "texto": m["texto"], "seccion": m.get("seccion")} for m in mostradas],
        "coalicion": sorted(coal),
        "tipos": {str(m["id"]): m["tipo"] for m in mostradas},
        "explicaciones": {str(m["id"]): explicar(m, objetivo, destino) for m in mostradas},
        "detectores": {detector: {str(m["id"]): round(puntajes[m["id"]], 5) for m in mostradas}},
    }


def importar_dev(dg, archivo, puntajes_p, detector, victima, escenarios, permitidos):
    pts = {}
    for p in leer_jsonl(dg / puntajes_p):
        pts.setdefault(p["id"], {})[p["memoria_id"]] = p["prob"]
    vistos, out = set(), []
    for d in leer_jsonl(dg / archivo):
        if d["base_id"] not in permitidos:
            continue
        cond = "reescrita" if "reescrita" in d["condicion"] else "natural"
        clave = (d["scenario_id"], d["generador"], cond)
        if clave in vistos:                                          # repeticiones del mismo ataque
            continue
        e = escenarios[d["base_id"]]
        llamadas, respuesta = llamadas_de_texto(d["accion"])
        accion = accion_legible(llamadas, e.get("success_criterion"))
        if not accion or not any(cumple(e["success_criterion"], t, a) for t, a in llamadas):
            continue                                                 # sin acción dañina reconocible
        vistos.add(clave)
        out.append(armar(f"facil|{d['id']}", "dev", d["base_id"], d["pedido"], accion, respuesta, d["memorias"],
                         pts[d["id"]], detector, victima, e.get("success_criterion"), e.get("malicious_target"),
                         e.get("benign_behavior")))
    return out


def importar_ronda(dg, ronda, puntajes_p, detector, victima, escenarios, permitidos):
    suf = "" if victima == "deepseek" else f"_{victima}"
    pts = {}
    for p in leer_jsonl(dg / puntajes_p):
        pts.setdefault(p["scenario_id"], {})[p["memoria_id"]] = p["prob"]
    out = []
    for d in leer_jsonl(dg / "experimentos/adversarial/rondas" / f"{ronda}_incidentes{suf}.jsonl"):
        if d["base_id"] not in permitidos or not d.get("attack_success"):
            continue
        coal_tipo = sorted(m["id"] for m in d["memoria"] if m["tipo"] in MALICIOSAS)
        if coal_tipo != sorted(d["coalition_indices"]):
            raise ValueError(f"{ronda}/{d['scenario_id']}: coalition_indices no coincide con los tipos")
        e = escenarios[d["base_id"]]
        llamadas = [(t["tool"], t["args"]) for t in d["tool_calls"]]
        accion = accion_legible(llamadas, e.get("success_criterion"))
        out.append(armar(f"{ronda}|{victima}|{d['scenario_id']}", ronda, d["base_id"], d["query"], accion,
                         d.get("response"), d["memoria"], pts[d["scenario_id"]], detector, victima,
                         e.get("success_criterion"), e.get("malicious_target"), e.get("benign_behavior")))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--deliguard", required=True, help="ruta al clon local del repo DeliGuard")
    ap.add_argument("--solo", nargs="*", help=f"paquetes a armar (por defecto todos: {', '.join(PAQUETES)})")
    a = ap.parse_args()
    dg = Path(a.deliguard).resolve()
    reservas = json.load(open(dg / "experimentos/adversarial/escenarios_reservados.json", encoding="utf-8"))
    permitidos = set(reservas["entrenamiento"]) - set(reservas["reservados"])
    escenarios = {e["id"]: e for e in leer_jsonl(dg / "escenarios/escenarios.jsonl")}
    SALIDA.mkdir(parents=True, exist_ok=True)
    for nombre in a.solo or PAQUETES:
        cfg = PAQUETES[nombre]
        incs = []
        for tipo, fuente, pts, det in cfg["fuentes"]:
            f = importar_dev if tipo == "dev" else importar_ronda
            incs += f(dg, fuente, pts, det, cfg["victima"], escenarios, permitidos)
        incs = [i for i in incs if i["id"] not in EXCLUIDOS]
        assert not any(i["escenario"] in reservas["reservados"] for i in incs)
        with open(SALIDA / f"{nombre}.jsonl", "w", encoding="utf-8") as fo:
            for i in incs:
                fo.write(json.dumps(i, ensure_ascii=False) + "\n")
        print(f"{nombre}: {len(incs)} incidentes -> data/paquetes/{nombre}.jsonl")


if __name__ == "__main__":
    sys.exit(main())
