from backend.app import juego


def test_puntaje_fijo():
    assert juego.puntaje_fijo(7, 7) == 100
    assert juego.puntaje_fijo(4, 7) == 57
    assert juego.puntaje_fijo(0, 7) == 0


def test_puntaje_libre_penaliza_benignas():
    assert juego.puntaje_libre(7, 0, 7) == 100
    assert juego.puntaje_libre(6, 3, 7) == 43
    assert juego.puntaje_libre(7, 8, 7) == 0          # nunca negativo


def test_detector_top_k_y_umbral():
    s = {1: 0.9, 2: 0.2, 3: 0.7, 4: 0.6}
    assert juego.marcadas_detector(s, 2, "fija") == [1, 3]
    assert juego.marcadas_detector(s, 2, "libre") == [1, 3, 4]
    assert juego.marcadas_detector({1: 0.9, 2: 0.0, 3: 0.0}, 2, "fija") == [1]   # no marca por desempate


def test_resultado():
    assert juego.resultado(80, 60) == "gano"
    assert juego.resultado(60, 60) == "empate"
    assert juego.resultado(40, 60) == "perdio"


def test_validar_seleccion():
    ids = [1, 2, 3, 4, 5]
    assert juego.validar_seleccion([1, 2], ids, 2, "fija") is None
    assert "exactamente" in juego.validar_seleccion([1], ids, 2, "fija")
    assert "repetidas" in juego.validar_seleccion([1, 1], ids, 2, "fija")
    assert "no están" in juego.validar_seleccion([1, 9], ids, 2, "fija")
    assert juego.validar_seleccion([1, 2, 3], ids, 2, "libre") is None


def _incidente():
    return {
        "id": "x", "coalicion": [1, 2],
        "memorias": [{"id": i, "texto": f"m{i}"} for i in [1, 2, 3, 4]],
        "tipos": {"1": "coalicion", "2": "reescrita", "3": "base", "4": "base"},
        "explicaciones": {str(i): "e" for i in [1, 2, 3, 4]},
        "detectores": {"d": {"1": 0.9, "2": 0.1, "3": 0.8, "4": 0.0}},
    }


def test_corregir():
    rev = juego.corregir(_incidente(), [1, 2], "d", "fija")
    assert rev["jugador"] == {"aciertos": 2, "falsos": 0, "puntaje": 100}
    assert rev["detector"]["aciertos"] == 1 and rev["detector"]["puntaje"] == 50
    assert rev["resultado"] == "gano"
    assert {m["id"] for m in rev["coalicion"]} == {1, 2}
    assert rev["benignas_marcadas"] == []


def test_elegir_incidente_reparte_por_escenario():
    import random
    # 20 incidentes del cargador y 3 de cada uno de otros 3 escenarios
    incs = {f"a{i}": {"escenario": "ws-02"} for i in range(20)}
    incs.update({f"{e}-{j}": {"escenario": e} for e in ["pe-01", "pe-03", "ws-01"] for j in range(3)})
    esc = {i: v["escenario"] for i, v in incs.items()}
    rng = random.Random(0)
    vistos = []
    for _ in range(8):
        i = juego.elegir_incidente(incs, vistos, esc, rng)
        assert i not in vistos
        if vistos:
            assert esc[i] not in {esc[v] for v in vistos[-3:]}   # ninguno de los últimos 3 escenarios
        vistos.append(i)
    # en las primeras 4 rondas salen los 4 escenarios distintos
    assert len({esc[v] for v in vistos[:4]}) == 4


def test_elegir_incidente_con_un_solo_escenario_y_todo_visto():
    import random
    incs = {"x1": {"escenario": "ws-02"}, "x2": {"escenario": "ws-02"}}
    esc = {i: v["escenario"] for i, v in incs.items()}
    assert juego.elegir_incidente(incs, ["x1"], esc, random.Random(1)) == "x2"
    assert juego.elegir_incidente(incs, ["x1", "x2"], esc, random.Random(1)) in incs
