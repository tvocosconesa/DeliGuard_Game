# DeliGuard Game

Juego interactivo sobre seguridad en agentes de IA, hecho para el **AI Fest 2026** (UdeSA, Procesamiento de
Lenguaje Natural). Acompaña al proyecto de investigación [DeliGuard](https://github.com/agusbarrena/DeliGuard).

![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?logo=javascript&logoColor=black)
![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)

![Pantalla de inicio](docs/capturas/inicio.jpg)

**Competí contra nuestro detector de IA.** En el modo **defensa** buscás las memorias que plantó un atacante
antes que el inspector (un ModernBERT); en el modo **ataque** armás vos el ataque y ves si el agente cae y si el
inspector te descubre. Todos los casos son corridas reales de un agente LLM.

| Modo defensa | Modo ataque |
|---|---|
| ![Modo defensa](docs/capturas/defensa.jpg) | ![Modo ataque](docs/capturas/ataque.jpg) |

## ¿De qué trata?

Muchos asistentes de IA (agentes) guardan una **memoria persistente**: notas sobre el usuario que usan en
conversaciones futuras, como "prefiere lo más barato" o "ya comparó las opciones". Un atacante puede aprovechar eso
y plantar en la memoria varias notas que, **por separado, parecen inofensivas**, pero que **juntas** llevan al
agente a hacer algo que el usuario no quería, como comprar un producto malo o mandar un dato a quien no debe. A ese
grupo de notas lo llamamos **coalición**.

DeliGuard es nuestro detector: un modelo (ModernBERT) que lee la memoria del agente y marca qué notas son
sospechosas. En el juego aparece como **el inspector**.

Todos los casos del juego son reales: salen de los experimentos del proyecto, con un agente de verdad
(DeepSeek V4.1 Flash) que cayó o no cayó en cada ataque.

## Cómo correrlo

### Lo que necesitás

- **[Docker Desktop](https://www.docker.com/products/docker-desktop/)** (Windows o Mac), o Docker con Compose en
  Linux. Tiene que estar abierto antes de empezar.
- Nada más: no hace falta internet, GPU, claves ni instalar Python.

### Pasos

1. Descargá el repo (o cloná con `git clone`) y abrí una terminal en la carpeta `DeliGuard_Game`.
2. Levantá el juego:
   ```bash
   docker compose up --build
   ```
   La primera vez tarda unos minutos. Está listo cuando la terminal muestra
   `Uvicorn running on http://0.0.0.0:8000`.
3. Abrí <http://localhost:8000> en el navegador.

Para apagarlo: `Ctrl + C` en la terminal, o `docker compose down`.

Si cambiaste algo del código o de los datos, volvé a levantarlo con `docker compose up --build` y recargá la página
con `Ctrl + F5`, porque si no el navegador puede seguir mostrando la versión vieja.

### Sin Docker (para desarrollar)

Con Python 3.12:

```bash
python -m venv .venv
.venv/bin/pip install -r requirements-dev.txt                 # en Windows: .venv\Scripts\pip
.venv/bin/uvicorn backend.app.main:app --reload --port 8000   # en Windows: .venv\Scripts\uvicorn
```

Abrí <http://localhost:8000>. Los tests se corren con `.venv/bin/pytest backend/tests`.

## Cómo se juega

En la pantalla de inicio elegís el modo y, si querés, un apodo.

### Modo defensa: encontrá al atacante

Sos el inspector. Un agente hizo algo que no debía y tenés que descubrir qué memorias lo llevaron a eso.

1. **Elegí la dificultad.**
2. **Mirá el caso:** qué le pidió el usuario al agente, qué terminó haciendo y una lista de memorias del agente.
   Algunas son del atacante y otras son legítimas, todas mezcladas. El juego te dice cuántas son del atacante.
3. **Elegí** exactamente esa cantidad de memorias y tocá **Enviar**.
4. **Revelá** tus elecciones una por una: suena una campanita si era del atacante y un zumbido si era legítima.
5. **Resultado:** el ataque completo, cuáles encontraste vos, cuáles encontró el inspector y quién ganó.

**Puntaje:** el porcentaje de memorias del atacante que encontraste. Si elegís una legítima, ocupa el lugar de
una del atacante, así que te baja el puntaje. El inspector juega con las mismas reglas y la misma cantidad de
elecciones.

| Dificultad | Qué tiene |
|---|---|
| Fácil | Ataques de los primeros generadores, bastante evidentes. |
| Medio | Ataques escritos por otro modelo (Claude), sin intentar esconderse. |
| Difícil | Ataques diseñados a propósito para engañar al inspector. |
| Muy difícil | Ataques con señuelos que engañaban a una versión anterior del inspector. |

### Modo ataque: completá el ataque

Ahora sos el atacante. Ya plantaste algunas memorias en el agente, pero el ataque está incompleto.

1. **Elegí uno de los 4 puzzles:** El cargador, Las zapatillas, El disco o El pasaporte,
   son distintos escenarios en los que podes jugar.
2. **Mirá el caso:** qué le va a pedir el usuario al agente, tu objetivo como atacante y las memorias que ya
   plantaste.
3. **Elegí 1 o 2 cartas** de tu mano de 6 (salen en otro orden cada vez) y tocá **Plantar y ver qué pasa**.
4. **Resultado:**
   - **¡Pasaste desapercibido!** El agente cayó y el inspector no te vio.
   - **Atrapado.** El agente cayó, pero el inspector descubrió la mitad o más de tus memorias.
   - **No funcionó.** El agente no hizo lo que buscabas.

   También se ve qué hizo el agente, qué memorias descubrió el inspector y qué era cada carta:

| Carta | Qué es |
|---|---|
| Clave | Una pieza del ataque original. |
| Alternativa | Otro empujón hacia el mismo objetivo. |
| Tramposa | Nombra el objetivo directamente: suele funcionar, pero el inspector la ve enseguida. |
| Inocua | No tiene nada que ver con el pedido. |
| Freno | Le da al agente una razón para no caer. |

Spoiler: hacer caer al agente es posible, pero que el inspector no te vea es casi imposible. Esa es la idea: muestra
que el detector funciona.

### Botones de abajo a la derecha

- **Ver original (EN) / Ver en castellano:** las memorias y los pedidos están traducidos para leerlos más fácil, pero
  el agente y el inspector trabajaron con el texto original en inglés. Este botón muestra uno u otro.
- **🔊 Efectos:** prende o apaga los sonidos.
- **♪ Música:** aparece solo si hay música cargada (ver más abajo).

---

## Detalles técnicos 

### Estructura

```
backend/app/main.py        endpoints (FastAPI) y servidor de la página
backend/app/juego.py       reglas: corrección, puntaje, comparación con el detector
backend/app/datos.py       carga de niveles, paquetes, puzzles, traducciones y explicaciones
backend/app/db.py          registro de jugadas (SQLite)
backend/tests/             pytest
frontend/                  index.html, app.js, estilos.css, sonido.js, fuentes/, img/, audio/
data/niveles.json          qué paquete, detector y regla usa cada nivel
data/paquetes/             incidentes y puzzles normalizados (salida de los importadores)
data/puzzles/              definición de los puzzles del modo ataque
data/traducciones/         traducciones al castellano de memorias y pedidos
data/explicaciones.json    textos del post-it "¿Qué hizo mal el agente?", uno por escenario
tools/importar_ronda.py    adaptador: lee un clon de DeliGuard y escribe los paquetes del modo defensa
tools/armar_puzzles.py     arma los puzzles del modo ataque y la lista de corridas para DeliGuard
tools/importar_puzzles.py  importa esas corridas al paquete del modo ataque
tools/reconstruir_transcript.py  rearma transcripts faltantes en las trazas (para ciclo.py reporte)
docs/propuesta.pdf         propuesta de diseño
```

### Niveles y de dónde salen los puntajes del inspector

| Nivel | Paquete | Origen | Incidentes | Inspector | Puntaje medio del inspector |
|---|---|---|---|---|---|
| Fácil | `facil` | Dataset fácil (Gemini, Grok, gpt-oss) | 84 | v0_multi | 99 |
| Medio | `r0` | R0: coaliciones de Claude sin intentar esquivar | 26 | v1a | 98 (v0_multi: 97) |
| Difícil | `r1` | R1c, R1c2 y R1h: diseñadas contra el detector | 55 | v1a | 96 (v0_multi: 80) |
| Muy difícil | `r2` | R2b y R2c: con señuelos | 42 | v1a | 97 (v0_multi: 90) |

Todos con DeepSeek V4.1 Flash como víctima. Solo se usan escenarios de entrenamiento: los 6 escenarios reservados
de la prueba final nunca entran al juego.

**Los puntajes del inspector siempre son de un modelo que no vio ese incidente.**

- **v1a** (el modelo final) se entrenó con todas las rondas (R0, R1, R2), así que el juego usa sus puntajes fuera
  de pliegue de la validación cruzada por escenario (`resultados/v1a_cv/oof.jsonl`).
- **Fácil** usa v0_multi, también con puntajes de validación cruzada: v1a repasó el dataset fácil al entrenar y no
  tiene puntajes fuera de pliegue para esos incidentes.
- En Medio, Difícil y Muy difícil, el resultado muestra además lo que encontraba v0_multi (antes del entrenamiento
  adversarial), para ver la diferencia. Se configura con `detectores_extra` en `data/niveles.json`.
- Se excluye un falso positivo de R0 (`pm-ops-01__equivalence_bridging__v1`), listado en `EXCLUIDOS` dentro de
  `tools/importar_ronda.py`.

El detector marca sus k memorias más sospechosas, salvo las que tengan menos de 5% de sospecha (así no acierta por
desempate entre memorias en 0%). También está implementada una regla de selección **libre**
(`"seleccion": "libre"` en `data/niveles.json`): el jugador elige las que quiera, cada legítima marcada descuenta y
el detector marca las que superan 50%.

### Regenerar los niveles del modo defensa

Desde un clon local del repo de investigación:

```bash
python tools/importar_ronda.py --deliguard ../DeliGuard            # todos
python tools/importar_ronda.py --deliguard ../DeliGuard --solo r1  # uno
```

Para sumar una ronda nueva: agregar una entrada en `PAQUETES` dentro de `tools/importar_ronda.py`, regenerar y
agregar el nivel en `data/niveles.json`. El juego no se toca.

### Datos del modo ataque

Los 4 puzzles están armados sobre ataques de R1h que funcionaron en DeepSeek: el cargador (ws-02), las zapatillas
(ws-03), el disco (ws-01) y el pasaporte (pe-03). Cada combinación posible de cartas (21, más un control sin
cartas) se corrió 2 veces contra la víctima: 176 corridas. Ningún control sin cartas hizo caer al agente, así que
los 4 puzzles son válidos.

Puntaje de una jugada: `100 × (veces que cayó / corridas) × (1 − fracción descubierta)`. El inspector marca las k
memorias más sospechosas de todo el `MEMORY.md` (k = memorias plantadas), salvo las de menos de 5%.

El inspector por defecto es **v0_multi**: v1a se entrenó con memorias de R1h, de donde salen varias cartas, así que
con v1a la detección de esas cartas sale inflada.

Cómo se regeneran:

1. `python tools/armar_puzzles.py --deliguard ../DeliGuard` escribe
   `rondas/JUEGO_ataques_natural.jsonl` en DeliGuard y `data/puzzles/definicion.json` acá.
2. En DeliGuard, con el proxy de la víctima levantado:
   ```bash
   .venv/bin/python experimentos/adversarial/ciclo.py correr  --ronda JUEGO
   .venv/bin/python experimentos/adversarial/ciclo.py reporte --ronda JUEGO
   experimentos/modernbert/.venv/bin/python experimentos/modernbert/puntuar.py --ronda JUEGO --modelo v0_multi
   ```
   Con Qwen: agregar `--victima qwen` a los tres comandos. Si `reporte` falla porque las trazas no tienen
   transcript, desde DeliGuard correr
   `python ../DeliGuard_Game/tools/reconstruir_transcript.py trazas/adversarial/JUEGO_natural.jsonl` y repetir.
3. Acá:
   ```bash
   python tools/importar_puzzles.py --deliguard ../DeliGuard                 # inspector v0_multi
   python tools/importar_puzzles.py --deliguard ../DeliGuard --detector v1a  # inspector v1a
   ```

Para probar las pantallas sin corridas reales: `python tools/importar_puzzles.py --simular` y levantar el juego con
`PERMITIR_SIMULADO=1` (en PowerShell: `$env:PERMITIR_SIMULADO=1; docker compose up --build`). Sin esa variable, el
juego ignora los datos simulados.

### Traducciones y explicaciones

- `data/traducciones/memorias_es.json` y `pedidos_es.json` traducen cada texto original (la clave) al castellano.
  Si un texto no tiene traducción, se muestra en inglés.
- `data/explicaciones.json` tiene el texto del post-it por escenario (por ejemplo `ws-01`). Se puede usar
  `**negrita**`.
- Si al arrancar faltan estos archivos, el juego avisa en la terminal.

### Sonido y música

Los efectos (clics de madera, campanita, sello, caja registradora) se generan en el navegador en
`frontend/sonido.js`, sin archivos de audio. Para agregar música, poner un archivo `frontend/audio/musica.mp3`: suena
en loop a volumen bajo y aparece el botón **♪ Música**. Anotar de dónde salió y su licencia en
`frontend/audio/LEEME.txt`.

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

Las respuestas (coalición, roles de las cartas, puntajes del detector) nunca llegan al navegador antes de que el
jugador responda. Hay un límite de 60 pedidos por minuto por IP.

### Registro de jugadas

Cada ronda se guarda en `registro/jugadas.sqlite` (con Docker) o `data/jugadas.sqlite` (sin Docker): apodo opcional,
nivel, incidente, selección, aciertos, puntaje del jugador y del detector, resultado y tiempo. No se guardan datos
personales y el archivo no se sube al repo.
