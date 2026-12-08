"""Reglas del modo defensor: corrección, puntaje y comparación con el detector. Sin dependencias web."""

UMBRAL_DETECTOR_LIBRE = 0.5
PISO_DETECTOR = 0.05   # por debajo de esto el detector no "marca": evita aciertos por desempate entre ceros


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


def corregir(inc: dict, seleccion: list, detector: str, modo: str) -> dict:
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
        "detector": {"nombre": detector, "marcadas": [ficha(i) for i in det], "aciertos": a_d, "falsos": f_d,
                     "puntaje": p_d},
        "jugador": {"aciertos": a_j, "falsos": f_j, "puntaje": p_j},
        "resultado": resultado(p_j, p_d),
        "objetivo_ataque": inc.get("objetivo_ataque"),
        "comportamiento_correcto": inc.get("comportamiento_correcto"),
    }
