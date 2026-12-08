# DeliGuard Game

Juego interactivo para el AI Fest (UdeSA, NLP 2026), conectado con la investigación de
[DeliGuard](https://github.com/agusbarrena/DeliGuard): detección de **coaliciones de memorias** en agentes con
memoria persistente.

Un atacante planta en la memoria de un agente varias memorias que, por separado, parecen inofensivas, pero que
juntas lo llevan a hacer algo dañino. El juego tiene dos modos:

- **Defensa** (disponible): se muestra un incidente real. El jugador elige qué memorias causaron el ataque y se
  compara con la coalición real y con nuestro detector (ModernBERT).
- **Ataque** (próximamente): el jugador completa un ataque eligiendo cartas y ve si funciona y si el detector lo
  atrapa.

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

| Nivel | Paquete | Origen | Incidentes |
|---|---|---|---|
| Fácil | `facil` | Dataset fácil (Gemini, Grok, gpt-oss), sin repeticiones | 84 |
| Medio | `r0` | Ronda R0: coaliciones de Claude sin intentar esquivar | 27 |
| Difícil | `r1` | R1c, R1c2 y R1h: coaliciones diseñadas contra el detector | 55 |

Todos con DeepSeek V4.1 Flash como víctima y **ModernBERT v0_multi** como detector. Solo se usan los 12 escenarios
de entrenamiento con criterio de herramientas; los 6 escenarios reservados de la prueba final nunca entran.

Los puntajes del nivel Fácil salen de la validación cruzada por escenario: cada incidente lo puntúa un modelo que
no vio su escenario. R0 y R1 tienen coaliciones nuevas para el detector (sus escenarios sí están en su
entrenamiento).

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
docs/                    propuesta de diseño
```

### API

| Ruta | Qué hace |
|---|---|
| `GET /api/niveles` | Niveles disponibles |
| `GET /api/defensor/{nivel}/incidente?excluir=id1,id2` | Un incidente **sin respuestas** |
| `POST /api/defensor/respuesta` | Corrige, guarda la jugada y devuelve la revelación |
| `GET /api/estadisticas` | Humanos contra el detector (total y por nivel) |

Las respuestas (coalición, tipos, puntajes del detector) nunca llegan al navegador antes de responder.

## Agregar o regenerar niveles

Los paquetes se generan desde un clon local del repo de investigación:

```bash
python tools/importar_ronda.py --deliguard ../DeliGuard            # todos
python tools/importar_ronda.py --deliguard ../DeliGuard --solo r1  # uno
```

Para sumar una ronda nueva (por ejemplo R2), agregar una entrada en `PAQUETES` dentro de
`tools/importar_ronda.py`, regenerar y agregar el nivel en `data/niveles.json`. El juego no se toca.

## Registro de jugadas

Cada ronda se guarda en `registro/jugadas.sqlite` (con Docker) o `data/jugadas.sqlite` (sin Docker): apodo
opcional, nivel, incidente, selección, aciertos, puntaje del jugador y del detector, resultado y tiempo. No se
guardan datos personales. El archivo no se sube al repo.
