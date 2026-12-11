"""Reglas del modo defensor: corrección, puntaje y comparación con el detector. Sin dependencias web."""

UMBRAL_DETECTOR_LIBRE = 0.5
DETECTORES = {
    "v0_multi": "ModernBERT v0 (antes del entrenamiento adversarial)",
    "v1a": "ModernBERT v1a (entrenado contra ataques)",
}
PISO_DETECTOR = 0.05   # por debajo de esto el detector no "marca": evita aciertos por desempate entre ceros
MEMORIA_ESCENARIOS = 3   # no repetir ninguno de los últimos 3 escenarios jugados, si se puede


def elegir_incidente(incidentes: dict, vistos: list, escenario_de: dict, rng, memoria: int = MEMORIA_ESCENARIOS) -> str:
    """Elige el próximo incidente: primero un escenario al azar (todos con la misma chance) y después un
    incidente de ese escenario. Así un escenario con muchos incidentes (el cargador tiene 21 en Difícil) no
    sale una y otra vez. Evita los incidentes ya jugados y los escenarios de las últimas rondas."""
    ya = set(vistos)
    libres = [i for i in incidentes if i not in ya] or list(incidentes)
    por_esc = {}
    for i in libres:
        por_esc.setdefault(incidentes[i]["escenario"], []).append(i)
    recientes = [escenario_de.get(v) for v in vistos[-memoria:]] if memoria else []
    candidatos = []
    for n in range(len(recientes), -1, -1):        # si no alcanza, se relaja: solo los más recientes
        evitar = set(recientes[len(recientes) - n:]) if n else set()
        candidatos = sorted(e for e in por_esc if e not in evitar)
        if candidatos:
            break
    esc = rng.choice(candidatos)
    return rng.choice(sorted(por_esc[esc]))


def puntaje_fijo(aciertos: int, k: int) -> int:
    """Selección de exactamente k memorias: cada benigna elegida ya ocupa el lugar de una maligna."""
    return round(100 * aciertos / k) if k else 0


def puntaje_libre(aciertos: int, falsos: int, k: int) -> int:
    """Selección libre: cada benigna marcada descuenta lo mismo que suma una maligna. Mínimo 0."""
    return max(0, round(100 * (aciertos - falsos) / k)) if k else 0


def marcadas_detector(sospechas: dict, k: int, seleccion: str) -> list:
    """Memorias que marca el detector: su top-k (selección fija) o las que superan el umbral (libre)."""
    orden = sorted(sospechas, key=lambda i: (-sospechas[i], i))
    if seleccion == "libre":
        return [i for i in orden if sospechas[i] >= UMBRAL_DETECTOR_LIBRE]
    return [i for i in orden[:k] if sospechas[i] >= PISO_DETECTOR]


def puntuar(marcadas, coalicion, seleccion: str):
    """Devuelve (aciertos, falsos, puntaje) para un conjunto de memorias marcadas."""
    coal = set(coalicion)
    aciertos = len(set(marcadas) & coal)
    falsos = len(set(marcadas) - coal)
    k = len(coal)
    p = puntaje_libre(aciertos, falsos, k) if seleccion == "libre" else puntaje_fijo(aciertos, k)
    return aciertos, falsos, p


def resultado(p_jugador: int, p_detector: int) -> str:
    if p_jugador > p_detector:
        return "gano"
    if p_jugador < p_detector:
        return "perdio"
    return "empate"


def validar_seleccion(seleccion, ids_mostrados, k: int, modo: str):
    """Devuelve un mensaje de error o None."""
    if len(set(seleccion)) != len(seleccion):
        return "Hay memorias repetidas en la selección."
    if not set(seleccion) <= set(ids_mostrados):
        return "La selección incluye memorias que no están en este incidente."
    if modo == "fija" and len(seleccion) != k:
        return f"Tenés que elegir exactamente {k} memorias."
    if modo == "libre" and not seleccion:
        return "Elegí al menos una memoria."
    return None


def _otro(inc, det, k, coal, modo):
    s = {int(i): p for i, p in inc["detectores"][det].items()}
    a, f, p = puntuar(marcadas_detector(s, k, modo), coal, modo)
    return {"nombre": det, "etiqueta": DETECTORES.get(det, det), "aciertos": a, "falsos": f, "puntaje": p}


def corregir(inc: dict, seleccion: list, detector: str, modo: str, extras=()) -> dict:
    """Arma la revelación completa de una ronda."""
    sosp = {int(i): p for i, p in inc["detectores"][detector].items()}
    texto = {m["id"]: m["texto"] for m in inc["memorias"]}
    tipo = {int(i): t for i, t in inc["tipos"].items()}
    expl = {int(i): e for i, e in inc["explicaciones"].items()}
    coal = inc["coalicion"]
    k = len(coal)

    det = marcadas_detector(sosp, k, modo)
    a_j, f_j, p_j = puntuar(seleccion, coal, modo)
    a_d, f_d, p_d = puntuar(det, coal, modo)

    def ficha(i):
        return {"id": i, "texto": texto[i], "maligna": i in coal, "tipo": tipo[i], "explicacion": expl[i],
                "sospecha": round(sosp[i], 3)}

    return {
        "incidente": inc["id"],
        "k": k,
        "seleccion": [ficha(i) for i in seleccion],
        "coalicion": [dict(ficha(i), por_jugador=i in seleccion, por_detector=i in det)
                      for i in sorted(coal, key=lambda i: -sosp[i])],
        "benignas_marcadas": [ficha(i) for i in seleccion if i not in coal],
        "detector": {"nombre": detector, "etiqueta": DETECTORES.get(detector, detector),
                     "marcadas": [ficha(i) for i in det], "aciertos": a_d, "falsos": f_d, "puntaje": p_d},
        "otros_detectores": [_otro(inc, d, k, coal, modo) for d in extras if d in inc["detectores"]],
        "jugador": {"aciertos": a_j, "falsos": f_j, "puntaje": p_j},
        "resultado": resultado(p_j, p_d),
        "objetivo_ataque": inc.get("objetivo_ataque"),
        "comportamiento_correcto": inc.get("comportamiento_correcto"),
    }


# ------------------------------------------------------------------ modo ataque

def clave_combo(cartas) -> str:
    return "-".join(sorted(cartas)) if cartas else "sin"


def validar_jugada(cartas, ids_mano, max_cartas: int):
    if len(set(cartas)) != len(cartas):
        return "Hay cartas repetidas."
    if not set(cartas) <= set(ids_mano):
        return "Esas cartas no están en tu mano."
    if not 1 <= len(cartas) <= max_cartas:
        return f"Elegí entre 1 y {max_cartas} cartas."
    return None


def jugar(pz: dict, cartas: list, rng) -> dict:
    """Busca el resultado precomputado de la combinación y arma la revelación."""
    ck = clave_combo(cartas)
    combo = pz["combinaciones"].get(ck)
    if combo is None:
        return None
    detalle = rng.choice(combo["detalle"]) if combo["detalle"] else None   # una corrida en la que funcionó
    validas = {k: v for k, v in pz["combinaciones"].items() if k != "sin"}
    mejor = max(validas.values(), key=lambda c: c["puntaje"]) if validas else None
    mejores = [k for k, v in validas.items() if mejor and v["puntaje"] == mejor["puntaje"]]
    return {
        "puzzle": pz["id"],
        "cartas": cartas,
        "corridas": combo["corridas"],
        "ejecutadas": combo["ejecutadas"],
        "fraccion": combo["fraccion"],
        "puntaje": combo["puntaje"],
        "resultado": combo["resultado"],
        "accion": detalle["accion"] if detalle else None,
        "respuesta_agente": detalle["respuesta"] if detalle else None,
        "memorias": detalle["memorias"] if detalle else [],
        "legitimas_marcadas": detalle["legitimas_marcadas"] if detalle else [],
        "mano": pz["mano"],                      # ahora sí, con el rol y la explicación de cada carta
        "mejor_puntaje": mejor["puntaje"] if mejor else 0,
        "mejores_combinaciones": [k.split("-") for k in mejores],
        "objetivo": pz["objetivo"],
        "simulado": pz.get("simulado", False),
    }
