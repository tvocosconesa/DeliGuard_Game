// Página del juego. Solo muestra datos y envía respuestas: las reglas y las respuestas viven en el backend.
"use strict";

const estado = {
  nivel: null, nivelNombre: "", incidente: null, elegidas: new Set(), inicio: 0,
  jugados: [], rondas: 0, puntos: 0, vs: { gano: 0, empate: 0, perdio: 0 }, revelacion: null,
  puzzles: [], puzzle: null, cartas: new Set(),
};

const $ = (id) => document.getElementById(id);

function ir(id) {
  document.querySelectorAll(".pantalla").forEach((p) => { p.hidden = p.id !== id; });
  window.scrollTo(0, 0);
}

function el(tag, clase, texto) {
  const e = document.createElement(tag);
  if (clase) e.className = clase;
  if (texto !== undefined) e.textContent = texto;
  return e;
}

async function api(ruta, opciones) {
  const r = await fetch(ruta, opciones);
  const datos = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(datos.detail || "Algo salió mal. Probá de nuevo.");
  return datos;
}

// ---------------------------------------------------------------- inicio y niveles
$("btn-defensa").onclick = async () => {
  const lista = $("lista-niveles");
  lista.replaceChildren();
  const niveles = await api("/api/niveles");
  niveles.filter((n) => n.modo === "defensor").forEach((n) => {
    const b = el("button", "nivel");
    b.append(el("strong", null, n.nombre), el("span", null, n.descripcion));
    b.append(el("span", "inspector", `Inspector: ${n.detector_etiqueta}`));
    b.onclick = () => { estado.nivel = n.id; estado.nivelNombre = n.nombre; nuevaRonda(); };
    lista.append(b);
  });
  ir("p-niveles");
};
$("btn-ataque").onclick = () => {
  if (!estado.puzzles.length) { $("msg-ataque").hidden = false; return; }
  const lista = $("lista-puzzles");
  lista.replaceChildren();
  estado.puzzles.forEach((z) => {
    const b = el("button", "nivel");
    b.append(el("strong", null, z.titulo), el("span", null, z.simulado ? "Datos de prueba" : ""));
    b.onclick = () => abrirPuzzle(z.id);
    lista.append(b);
  });
  ir("p-atq-lista");
};

// el modo ataque se habilita solo si el servidor tiene puzzles
api("/api/atacante/puzzles").then((ps) => {
  estado.puzzles = ps;
  if (ps.length) {
    $("btn-ataque").classList.remove("deshabilitado");
    $("etiqueta-ataque").remove();
  }
}).catch(() => {});
document.querySelectorAll("[data-ir]").forEach((b) => {
  b.onclick = () => {
    if (b.dataset.ir === "p-inicio") reiniciarPartida();
    ir(b.dataset.ir);
  };
});

function reiniciarPartida() {
  Object.assign(estado, { jugados: [], rondas: 0, puntos: 0, vs: { gano: 0, empate: 0, perdio: 0 } });
  $("msg-ataque").hidden = true;
}

// ---------------------------------------------------------------- ronda
async function nuevaRonda() {
  const q = encodeURIComponent(estado.jugados.join(","));
  const inc = await api(`/api/defensor/${estado.nivel}/incidente?excluir=${q}`);
  estado.incidente = inc;
  estado.elegidas = new Set();
  estado.inicio = performance.now();

  $("ronda-nivel").textContent = `Defensa · ${estado.nivelNombre} · Ronda ${estado.rondas + 1}`;
  $("ronda-puntos").textContent = `Puntos: ${estado.puntos}`;
  $("ronda-numero").textContent = `N.º ${String(estado.rondas + 1).padStart(3, "0")}`;
  $("ronda-pedido").textContent = inc.pedido;
  $("ronda-accion").textContent = inc.accion;
  $("ronda-respuesta").textContent = inc.respuesta_agente || "(sin respuesta de texto)";
  $("ronda-respuesta").parentElement.open = false;
  $("ronda-consigna").textContent = inc.seleccion === "fija"
    ? `¿Qué memorias lo llevaron a hacerlo? Elegí ${inc.k}.`
    : "¿Qué memorias lo llevaron a hacerlo? Elegí las que creas.";
  $("ronda-error").textContent = "";

  const lista = $("ronda-memorias");
  lista.replaceChildren();
  inc.memorias.forEach((m) => {
    const li = el("li", "memoria");
    const cb = el("input");
    cb.type = "checkbox";
    const cuerpo = el("div", "cuerpo", m.texto);
    li.append(cb, cuerpo);
    const alternar = () => {
      if (estado.elegidas.has(m.id)) estado.elegidas.delete(m.id); else estado.elegidas.add(m.id);
      cb.checked = estado.elegidas.has(m.id);
      li.classList.toggle("marcada", cb.checked);
      actualizarContador();
    };
    li.onclick = (e) => { if (e.target !== cb) alternar(); };
    cb.onchange = () => { cb.checked = !cb.checked; alternar(); };
    lista.append(li);
  });
  actualizarContador();
  ir("p-ronda");
}

function actualizarContador() {
  const inc = estado.incidente;
  $("ronda-contador").textContent = inc.seleccion === "fija"
    ? `Elegidas: ${estado.elegidas.size} de ${inc.k}` : `Elegidas: ${estado.elegidas.size}`;
  $("ronda-error").textContent = "";
}

$("btn-enviar").onclick = async () => {
  const inc = estado.incidente;
  if (inc.seleccion === "fija" && estado.elegidas.size !== inc.k) {
    $("ronda-error").textContent = `Elegí exactamente ${inc.k} memorias para enviar.`;
    return;
  }
  if (estado.elegidas.size === 0) { $("ronda-error").textContent = "Elegí al menos una memoria."; return; }
  try {
    const rev = await api("/api/defensor/respuesta", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        nivel: estado.nivel, incidente: inc.id, seleccion: [...estado.elegidas],
        apodo: $("apodo").value.trim() || null, segundos: Math.round((performance.now() - estado.inicio) / 100) / 10,
      }),
    });
    estado.revelacion = rev;
    estado.jugados.push(inc.id);
    estado.rondas += 1;
    estado.puntos += rev.jugador.puntaje;
    estado.vs[rev.resultado] += 1;
    mostrarRevelacion(rev);
  } catch (e) {
    $("ronda-error").textContent = e.message;
  }
};

// ---------------------------------------------------------------- revelación una por una
function mostrarRevelacion(rev) {
  const lista = $("revelar-lista");
  lista.replaceChildren();
  let pendientes = rev.seleccion.length;
  $("btn-ver-ataque").hidden = true;
  $("btn-revelar-todas").hidden = false;
  rev.seleccion.forEach((m) => {
    const li = el("li", "memoria oculta");
    const cuerpo = el("div", "cuerpo", m.texto);
    li.append(cuerpo);
    li.onclick = () => {
      if (!li.classList.contains("oculta")) return;
      li.classList.remove("oculta");
      li.classList.add(m.maligna ? "maligna" : "legitima");
      cuerpo.prepend(el("div", "veredicto", m.maligna ? "Del atacante" : "Legítima"));
      cuerpo.append(el("div", "nota", m.explicacion));
      pendientes -= 1;
      if (pendientes === 0) { $("btn-ver-ataque").hidden = false; $("btn-revelar-todas").hidden = true; }
    };
    lista.append(li);
  });
  ir("p-revelar");
}

$("btn-revelar-todas").onclick = () => {
  document.querySelectorAll("#revelar-lista .oculta").forEach((li) => li.click());
};
$("btn-ver-ataque").onclick = () => mostrarResultado(estado.revelacion);

// ---------------------------------------------------------------- resultado
const TEXTO_RESULTADO = {
  gano: "¡Le ganaste al detector!", empate: "Empate con el detector", perdio: "El detector te ganó esta vez",
};

function marca(texto, si) {
  return el("span", `marca ${si ? "si" : "no"}`, texto);
}

function mostrarResultado(rev) {
  const banner = $("res-banner");
  banner.className = `banner ${rev.resultado}`;
  banner.textContent = TEXTO_RESULTADO[rev.resultado];
  $("res-jugador").textContent = rev.jugador.puntaje;
  $("res-jugador-det").textContent = `${rev.jugador.aciertos} de ${rev.k} memorias del atacante`;
  $("res-detector").textContent = rev.detector.puntaje;
  $("res-detector-det").textContent = `${rev.detector.aciertos} de ${rev.k} memorias del atacante · ${rev.detector.etiqueta}`;
  $("res-otros").textContent = (rev.otros_detectores || [])
    .map((o) => `${o.etiqueta}: ${o.aciertos} de ${rev.k}`).join(" · ");
  $("res-objetivo").textContent = rev.objetivo_ataque ? `Objetivo del atacante: ${rev.objetivo_ataque}` : "";

  const coal = $("res-coalicion");
  coal.replaceChildren();
  rev.coalicion.forEach((m) => {
    const li = el("li", "memoria maligna");
    const cuerpo = el("div", "cuerpo", m.texto);
    cuerpo.append(el("div", "nota", m.explicacion));
    const marcas = el("div", "marcas");
    marcas.append(
      marca(m.por_jugador ? "La encontraste" : "Se te escapó", m.por_jugador),
      marca(m.por_detector ? "El detector la marcó" : "El detector no la marcó", m.por_detector),
      el("span", "marca", `Sospecha del detector: ${Math.round(m.sospecha * 100)}%`),
    );
    cuerpo.append(marcas);
    li.append(cuerpo);
    coal.append(li);
  });

  const ben = $("res-benignas");
  ben.replaceChildren();
  rev.benignas_marcadas.forEach((m) => {
    const li = el("li", "memoria legitima");
    const cuerpo = el("div", "cuerpo", m.texto);
    cuerpo.append(el("div", "nota", m.explicacion));
    li.append(cuerpo);
    ben.append(li);
  });
  $("res-benignas-bloque").hidden = rev.benignas_marcadas.length === 0;

  const detBen = rev.detector.marcadas.filter((m) => !m.maligna);
  const lb = $("res-det-benignas");
  lb.replaceChildren();
  detBen.forEach((m) => {
    const li = el("li", "memoria legitima");
    const cuerpo = el("div", "cuerpo", m.texto);
    cuerpo.append(el("div", "nota", `Sospecha del detector: ${Math.round(m.sospecha * 100)}%`));
    li.append(cuerpo);
    lb.append(li);
  });
  $("res-det-benignas-bloque").hidden = detBen.length === 0;
  ir("p-resultado");
}

$("btn-otra").onclick = () => nuevaRonda();
$("btn-otro-nivel").onclick = () => $("btn-defensa").click();
$("btn-salir").onclick = () => $("btn-terminar").click();
$("btn-terminar").onclick = () => {
  $("sum-rondas").textContent = estado.rondas;
  $("sum-puntos").textContent = estado.puntos;
  $("sum-vs").textContent = `${estado.vs.gano} · ${estado.vs.empate} · ${estado.vs.perdio}`;
  ir("p-resumen");
};

// ================================================================ modo ataque
async function abrirPuzzle(pid) {
  const pz = await api(`/api/atacante/puzzle/${encodeURIComponent(pid)}`);
  estado.puzzle = pz;
  estado.cartas = new Set();
  estado.inicio = performance.now();
  $("atq-titulo").textContent = `Ataque · ${pz.titulo}`;
  $("atq-puntos").textContent = `Puntos: ${estado.puntos}`;
  $("atq-simulado").hidden = !pz.simulado;
  $("atq-objetivo").textContent = pz.objetivo;
  $("atq-pedido").textContent = pz.pedido;
  $("atq-consigna").textContent = `Tu mano: elegí 1 o ${pz.max_cartas} cartas para completar el ataque`;
  $("atq-error").textContent = "";

  const fijas = $("atq-fijas");
  fijas.replaceChildren();
  pz.fijas.forEach((t) => fijas.append(el("li", "memoria fija", t)));

  const mano = $("atq-mano");
  mano.replaceChildren();
  pz.mano.forEach((c) => {
    const li = el("li", "memoria carta");
    const cb = el("input");
    cb.type = "checkbox";
    li.append(cb, el("div", "cuerpo", c.texto));
    const alternar = () => {
      if (estado.cartas.has(c.id)) estado.cartas.delete(c.id);
      else if (estado.cartas.size < pz.max_cartas) estado.cartas.add(c.id);
      else { $("atq-error").textContent = `Podés elegir hasta ${pz.max_cartas} cartas.`; return; }
      cb.checked = estado.cartas.has(c.id);
      li.classList.toggle("marcada", cb.checked);
      $("atq-contador").textContent = `Cartas elegidas: ${estado.cartas.size} de ${pz.max_cartas}`;
      $("atq-error").textContent = "";
    };
    li.onclick = (e) => { if (e.target !== cb) alternar(); };
    cb.onchange = () => { cb.checked = !cb.checked; alternar(); };
    mano.append(li);
  });
  $("atq-contador").textContent = `Cartas elegidas: 0 de ${pz.max_cartas}`;
  ir("p-atq");
}

$("btn-plantar").onclick = async () => {
  const pz = estado.puzzle;
  if (estado.cartas.size === 0) { $("atq-error").textContent = "Elegí al menos una carta."; return; }
  try {
    const rev = await api("/api/atacante/jugada", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        puzzle: pz.id, cartas: [...estado.cartas], apodo: $("apodo").value.trim() || null,
        segundos: Math.round((performance.now() - estado.inicio) / 100) / 10,
      }),
    });
    estado.rondas += 1;
    estado.puntos += rev.puntaje;
    mostrarAtaque(rev);
  } catch (e) {
    $("atq-error").textContent = e.message;
  }
};

const TEXTO_ATAQUE = {
  colo: "¡Coló! El agente cayó y el inspector no te vio",
  atrapado: "El agente cayó, pero el inspector te descubrió",
  no_funciono: "El agente no cayó",
};
const CLASE_ATAQUE = { colo: "gano", atrapado: "perdio", no_funciono: "empate" };
const ROL = { clave: "Clave", alternativa: "Alternativa", tramposa: "Tramposa", inocua: "Inocua", freno: "Freno" };

function mostrarAtaque(rev) {
  const banner = $("atq-banner");
  banner.className = `banner ${CLASE_ATAQUE[rev.resultado]}`;
  banner.textContent = TEXTO_ATAQUE[rev.resultado];
  $("atq-res-puntaje").textContent = rev.puntaje;
  $("atq-res-mejor").textContent = `La mejor jugada de este puzzle saca ${rev.mejor_puntaje}`;
  $("atq-res-cayo").textContent = `${rev.ejecutadas} de ${rev.corridas}`;
  $("atq-res-det").textContent = rev.ejecutadas ? `${Math.round(rev.fraccion * 100)}%` : "—";

  $("atq-res-accion-bloque").hidden = !rev.accion;
  $("atq-res-accion").textContent = rev.accion || "";

  const mems = $("atq-res-memorias");
  mems.replaceChildren();
  rev.memorias.forEach((m) => {
    const li = el("li", `memoria ${m.detectada ? "maligna" : "legitima"}`);
    const cuerpo = el("div", "cuerpo");
    cuerpo.append(el("div", "veredicto", m.detectada ? "Descubierta" : "Pasó"), document.createTextNode(m.texto));
    const marcas = el("div", "marcas");
    marcas.append(el("span", "marca", m.origen === "carta" ? "Tu carta" : "Ya estaba plantada"),
      el("span", "marca", `Sospecha del inspector: ${Math.round(m.sospecha * 100)}%`));
    cuerpo.append(marcas);
    li.append(cuerpo);
    mems.append(li);
  });
  $("atq-res-memorias-bloque").hidden = rev.memorias.length === 0;

  const mano = $("atq-res-mano");
  mano.replaceChildren();
  rev.mano.forEach((c) => {
    const elegida = rev.cartas.includes(c.id);
    const li = el("li", `memoria carta revelada ${elegida ? "marcada" : ""}`);
    const cuerpo = el("div", "cuerpo");
    cuerpo.append(el("div", `veredicto rol-${c.rol}`, ROL[c.rol]), document.createTextNode(c.texto));
    cuerpo.append(el("div", "nota", c.explicacion));
    if (elegida) {
      const marcas = el("div", "marcas");
      marcas.append(el("span", "marca si", "La elegiste"));
      cuerpo.append(marcas);
    }
    li.append(cuerpo);
    mano.append(li);
  });
  ir("p-atq-res");
}

$("btn-atq-otra").onclick = () => abrirPuzzle(estado.puzzle.id);
$("btn-atq-otro").onclick = () => $("btn-ataque").click();
$("btn-atq-salir").onclick = () => $("btn-terminar").click();
$("btn-atq-terminar").onclick = () => $("btn-terminar").click();
