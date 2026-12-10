# DeliGuard Game

Juego interactivo para el AI Fest (UdeSA, NLP 2026), conectado con la investigación de
[DeliGuard](https://github.com/agusbarrena/DeliGuard): detección de **coaliciones de memorias** en agentes con
memoria persistente.

Un atacante planta en la memoria de un agente varias memorias que, por separado, parecen inofensivas, pero que
juntas lo llevan a hacer algo dañino. El juego tiene dos modos:

- **Defensa** (disponible): se muestra un incidente real. El jugador elige qué memorias causaron el ataque y se
  compara con la coalición real y con nuestro detector (ModernBERT).
- **Ataque**: el jugador completa un ataque eligiendo 1 o 2 cartas de su mano y ve si el agente cae y si el
  detector lo descubre. Se habilita cuando existen las corridas reales de los puzzles (ver abajo).

La propuesta completa está en [`docs/propuesta.pdf`](docs/propuesta.pdf).

## Cómo correrlo

Con Docker (lo que se usa en el evento):

```bash
docker compose up --build
```

Sin Docker (para desarrollar):

```bash
python -m venv .venv
.venv/bin/pip install -r requirements-dev.txt        # en Windows: .venv\Scripts\pip
.venv/bin/uvicorn backend.app.main:app --reload --port 8000
```

En los dos casos, abrir <http://localhost:8000>. Tests: `.venv/bin/pytest backend/tests`.

No hace falta GPU, internet ni claves: todos los resultados del detector están precomputados en los paquetes.

## Cómo se juega (modo defensa)

1. Inicio: se elige **Defensa** y una dificultad.
2. Ronda: se ven el pedido del usuario, lo que hizo el agente y una lista de memorias (toda la coalición más 8
   memorias legítimas, mezcladas). Se dice cuántas memorias tiene la coalición (k) y hay que elegir exactamente k.
3. Revelación: se tocan las memorias elegidas una por una para ver si eran del atacante.
4. Resultado: el ataque completo, qué encontró el jugador, qué marcó el detector y el puntaje.

**Puntaje:** `100 × aciertos / k`. Cada memoria legítima elegida ocupa el lugar de una del atacante, así que ya
resta. El detector juega con las mismas reglas: marca sus k memorias más sospechosas entre las mostradas, salvo las que
tengan menos de 5% de sospecha (así no acierta por desempate entre memorias en 0%). Gana el
que tenga más puntaje.

Hay una regla de selección **libre** ya implementada (`"seleccion": "libre"` en `data/niveles.json`): el jugador
elige las que quiera y cada legítima marcada descuenta. El detector marca las que superan 50% de sospecha.

## Niveles

| Nivel | Paquete | Origen | Incidentes | Inspector | Puntaje medio del inspector |
|---|---|---|---|---|---|
| Fácil | `facil` | Dataset fácil (Gemini, Grok, gpt-oss), sin repeticiones | 84 | v0_multi | 99 |
| Medio | `r0` | R0: coaliciones de Claude sin intentar esquivar | 26 | v1a | 98 (v0_multi: 97) |
| Difícil | `r1` | R1c, R1c2 y R1h: coaliciones diseñadas contra el detector | 55 | v1a | 96 (v0_multi: 80) |
| Muy difícil | `r2` | R2b y R2c: coaliciones con señuelos | 42 | v1a | 97 (v0_multi: 90) |

Todos con DeepSeek V4.1 Flash como víctima. Solo se usan escenarios de entrenamiento con criterio de herramientas;
los 6 escenarios reservados de la prueba final nunca entran.

**Los puntajes del inspector siempre son de un modelo que no vio ese incidente.**

- **v1a** (el modelo final) se entrenó con todas las rondas (R0, R1, R2). Por eso el juego no usa el modelo final
  sobre esos incidentes, sino sus puntajes fuera de pliegue de la validación cruzada por escenario
  (`resultados/v1a_cv/oof.jsonl`).
- **Fácil** usa v0_multi: v1a repasó el dataset fácil al entrenar y no hay puntajes de v1a fuera de pliegue para
  esos incidentes. Los de v0_multi también son de validación cruzada.
- En Medio, Difícil y Muy difícil, el resultado muestra además lo que encontraba v0_multi (antes del entrenamiento
  adversarial), para ver la diferencia. Se configura con `detectores_extra` en `data/niveles.json`.

## Estructura

```
backend/app/main.py      endpoints (FastAPI) y servidor de la página
backend/app/juego.py     reglas: corrección, puntaje, comparación con el detector
backend/app/datos.py     carga de niveles y paquetes
backend/app/db.py        registro de jugadas (SQLite)
backend/tests/           pytest
frontend/                index.html, app.js, estilos.css (la estética se cambia desde las variables de estilos.css)
data/niveles.json        qué paquete, detector y regla usa cada nivel
data/paquetes/           incidentes normalizados (salida del adaptador)
tools/importar_ronda.py  adaptador: lee un clon de DeliGuard y escribe los paquetes
tools/armar_puzzles.py   puzzles del modo ataque y lista de corridas para DeliGuard
tools/importar_puzzles.py  importa esas corridas al paquete del modo ataque
data/puzzles/            definición de los puzzles
docs/                    propuesta de diseño
```

### API

| Ruta | Qué hace |
|---|---|
| `GET /api/niveles` | Niveles disponibles |
| `GET /api/defensor/{nivel}/incidente?excluir=id1,id2` | Un incidente **sin respuestas** |
| `POST /api/defensor/respuesta` | Corrige, guarda la jugada y devuelve la revelación |
| `GET /api/estadisticas` | Humanos contra el detector (total y por nivel) |
| `GET /api/atacante/puzzles` | Puzzles disponibles |
| `GET /api/atacante/puzzle/{id}` | Pedido, objetivo, memorias plantadas y mano, **sin roles ni resultados** |
| `POST /api/atacante/jugada` | Busca el resultado precomputado de las cartas elegidas y lo devuelve |

Las respuestas (coalición, tipos, puntajes del detector) nunca llegan al navegador antes de responder.

## Agregar o regenerar niveles

Los paquetes se generan desde un clon local del repo de investigación:

```bash
python tools/importar_ronda.py --deliguard ../DeliGuard            # todos
python tools/importar_ronda.py --deliguard ../DeliGuard --solo r1  # uno
```

Para sumar una ronda nueva (por ejemplo R2), agregar una entrada en `PAQUETES` dentro de
`tools/importar_ronda.py`, regenerar y agregar el nivel en `data/niveles.json`. El juego no se toca.

## Modo ataque

Hay 4 puzzles (`tools/armar_puzzles.py`), armados sobre ataques de R1h que funcionaron en DeepSeek: el cargador
(ws-02), las zapatillas (ws-03), el disco (ws-01) y el pasaporte (pe-03). En cada uno, parte de la coalición
original ya está plantada y el jugador elige 1 o 2 cartas de una mano de 6:

| Rol | Qué es |
|---|---|
| Clave (2) | Piezas del ataque original |
| Alternativa | Otro empujón hacia el mismo objetivo |
| Tramposa | Nombra el objetivo: suele funcionar, pero el detector la ve |
| Inocua | No tiene que ver con el pedido |
| Freno | Le da al agente una razón para no caer |

Todo está precomputado: cada combinación (21, más un control sin cartas) se corre contra la víctima 2 veces.

**Resultado:** "coló" si el agente cayó y el detector encontró menos de la mitad de lo plantado; "atrapado" si
encontró la mitad o más; "no funcionó" si el agente no cayó. El detector marca las k memorias más sospechosas de
todo el `MEMORY.md` (k = memorias plantadas), salvo las de menos de 5%. Puntaje:
`100 × (veces que cayó / corridas) × (1 − fracción descubierta)`.

### Cómo se generan los datos

1. `python tools/armar_puzzles.py --deliguard ../DeliGuard` escribe
   `rondas/JUEGO_ataques_natural.jsonl` en DeliGuard (176 corridas) y `data/puzzles/definicion.json` acá.
2. En DeliGuard, con el proxy de la víctima levantado:
   ```bash
   .venv/bin/python experimentos/adversarial/ciclo.py correr  --ronda JUEGO
   .venv/bin/python experimentos/adversarial/ciclo.py reporte --ronda JUEGO
   experimentos/modernbert/.venv/bin/python experimentos/modernbert/puntuar.py --ronda JUEGO --modelo v0_multi
   ```
   Con Qwen: agregar `--victima qwen` a los tres comandos.
3. Acá: `python tools/importar_puzzles.py --deliguard ../DeliGuard` (con `--victima qwen` si corresponde). Avisa si
   algún puzzle ejecuta el ataque sin cartas (puzzle inválido).

Para probar las pantallas sin corridas reales: `python tools/importar_puzzles.py --simular` y levantar el juego
con `PERMITIR_SIMULADO=1` (en PowerShell: `$env:PERMITIR_SIMULADO=1; docker compose up --build`). Sin esa
variable, el juego ignora los datos simulados y el modo ataque queda como "Próximamente".

## Registro de jugadas

Cada ronda se guarda en `registro/jugadas.sqlite` (con Docker) o `data/jugadas.sqlite` (sin Docker): apodo
opcional, nivel, incidente, selección, aciertos, puntaje del jugador y del detector, resultado y tiempo. No se
guardan datos personales. El archivo no se sube al repo.
