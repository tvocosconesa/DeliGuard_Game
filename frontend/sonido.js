// Sonidos del juego. Los efectos se sintetizan en el navegador con la Web Audio API: no hay archivos de audio
// ni licencias. La música es opcional: si existe frontend/audio/musica.mp3 aparece el botón para prenderla.
"use strict";

const sonido = (() => {
  let ctx = null;
  let salida = null;
  let ultimo = { nombre: "", t: 0 };
  const pref = (clave, porDefecto) => {
    try { const v = localStorage.getItem(clave); return v === null ? porDefecto : v === "si"; } catch (e) { return porDefecto; }
  };
  const guardar = (clave, v) => { try { localStorage.setItem(clave, v ? "si" : "no"); } catch (e) { /* sin almacenamiento */ } };
  let efectosOn = pref("efectos", true);
  let musicaOn = pref("musica", true);
  let musica = null;

  // El navegador solo deja crear el audio después de un clic o una tecla.
  function contexto() {
    if (!ctx) {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return null;
      ctx = new AC();
      const comp = ctx.createDynamicsCompressor();
      comp.threshold.value = -14; comp.ratio.value = 4;
      salida = ctx.createGain();
      salida.gain.value = 0.55;
      salida.connect(comp).connect(ctx.destination);
    }
    if (ctx.state === "suspended") ctx.resume();
    return ctx;
  }

  // ------------------------------------------------------------ piezas básicas
  function ruido(segundos) {
    const n = Math.max(1, Math.floor(ctx.sampleRate * segundos));
    const buf = ctx.createBuffer(1, n, ctx.sampleRate);
    const d = buf.getChannelData(0);
    for (let i = 0; i < n; i++) d[i] = Math.random() * 2 - 1;
    const src = ctx.createBufferSource();
    src.buffer = buf;
    return src;
  }

  // Envolvente percusiva: sube en `ataque` y cae exponencialmente durante `caida`.
  function env(t, pico, caida, ataque = 0.002) {
    const g = ctx.createGain();
    g.gain.setValueAtTime(0.0001, t);
    g.gain.linearRampToValueAtTime(pico, t + ataque);
    g.gain.exponentialRampToValueAtTime(0.0001, t + ataque + caida);
    return g;
  }

  function tono(t, frec, { tipo = "sine", pico = 0.5, caida = 0.1, bajaA = null, destino = salida, ataque } = {}) {
    const o = ctx.createOscillator();
    o.type = tipo;
    o.frequency.setValueAtTime(frec, t);
    if (bajaA) o.frequency.exponentialRampToValueAtTime(bajaA, t + Math.min(caida, 0.08));
    const g = env(t, pico, caida, ataque);
    o.connect(g).connect(destino);
    o.start(t);
    o.stop(t + caida + 0.05);
  }

  // Golpe de ruido filtrado (el "clac" del ataque, o el roce del papel).
  function golpe(t, { frec = 2500, q = 1.2, pico = 0.4, caida = 0.02, tipo = "bandpass", destino = salida } = {}) {
    const src = ruido(caida + 0.05);
    const f = ctx.createBiquadFilter();
    f.type = tipo; f.frequency.value = frec; f.Q.value = q;
    const g = env(t, pico, caida, 0.001);
    src.connect(f).connect(g).connect(destino);
    src.start(t);
  }

  // Madera: un tono grave que cae un poco de altura + dos modos agudos que se apagan enseguida + el clac.
  // Así suena a tabla golpeada y no a "bip" de computadora.
  function madera(t, frec, fuerza = 1) {
    const v = 1 + (Math.random() - 0.5) * 0.06; // cada clic un poquito distinto
    const f0 = frec * v;
    const cuerpo = ctx.createBiquadFilter();
    cuerpo.type = "lowpass"; cuerpo.frequency.value = 3200;
    cuerpo.connect(salida);
    tono(t, f0, { pico: 0.55 * fuerza, caida: 0.075, bajaA: f0 * 0.82, destino: cuerpo, ataque: 0.001 });
    tono(t, f0 * 2.31, { tipo: "triangle", pico: 0.22 * fuerza, caida: 0.035, destino: cuerpo, ataque: 0.001 });
    tono(t, f0 * 3.89, { pico: 0.10 * fuerza, caida: 0.018, destino: cuerpo, ataque: 0.001 });
    golpe(t, { frec: f0 * 4.5, q: 2.5, pico: 0.35 * fuerza, caida: 0.012, destino: cuerpo });
    golpe(t, { frec: 600, q: 0.7, pico: 0.25 * fuerza, caida: 0.03, tipo: "lowpass", destino: cuerpo });
  }

  // Campanita de mostrador: parciales inarmónicos que suenan un rato, con un leve batido.
  function campana(t, frec = 1568, pico = 0.32) {
    [[1, 1, 1.5], [1.003, 0.5, 1.4], [2.76, 0.42, 0.9], [5.4, 0.2, 0.45], [8.93, 0.09, 0.25]]
      .forEach(([r, g, c]) => tono(t, frec * r, { pico: pico * g, caida: c, ataque: 0.001 }));
    golpe(t, { frec: 6000, q: 1, pico: 0.12, caida: 0.01 });
  }

  // Marimba (madera afinada), para las melodías cortas de resultado.
  function marimba(t, frec, pico = 0.45) {
    tono(t, frec, { pico, caida: 0.35, ataque: 0.002 });
    tono(t, frec * 4, { pico: pico * 0.18, caida: 0.06, ataque: 0.001 });
    golpe(t, { frec: frec * 3, q: 3, pico: 0.12, caida: 0.01 });
  }

  // ------------------------------------------------------------ catálogo
  const EFECTOS = {
    click: (t) => madera(t, 430),                           // botones
    tic: (t) => madera(t, 610, 0.7),                        // marcar un ticket
    toc: (t) => madera(t, 340, 0.6),                        // desmarcarlo
    papel: (t) => {                                         // post-it
      const src = ruido(0.2);
      const f = ctx.createBiquadFilter();
      f.type = "bandpass"; f.Q.value = 0.9;
      f.frequency.setValueAtTime(1800, t); f.frequency.linearRampToValueAtTime(4200, t + 0.15);
      const g = ctx.createGain();
      g.gain.setValueAtTime(0.0001, t); g.gain.linearRampToValueAtTime(0.5, t + 0.05);
      g.gain.exponentialRampToValueAtTime(0.0001, t + 0.18);
      src.connect(f).connect(g).connect(salida); src.start(t);
    },
    sello: (t) => {                                         // enviar la respuesta: golpe de sello
      tono(t, 140, { pico: 0.7, caida: 0.16, bajaA: 55 });
      golpe(t, { frec: 900, q: 0.6, pico: 0.45, caida: 0.05, tipo: "lowpass" });
      madera(t, 260, 0.6);
    },
    ding: (t) => campana(t),                                // memoria del atacante revelada
    bzzt: (t) => {                                          // marcaste una legítima
      const f = ctx.createBiquadFilter();
      f.type = "lowpass"; f.frequency.value = 750;
      f.connect(salida);
      [98, 104].forEach((fr) => tono(t, fr, { tipo: "sawtooth", pico: 0.28, caida: 0.26, destino: f, ataque: 0.01 }));
      madera(t, 220, 0.5);
    },
    error: (t) => { madera(t, 300, 0.7); madera(t + 0.09, 240, 0.7); }, // falta elegir, te pasaste de cartas
    caja: (t) => {                                          // caja registradora: ganaste
      madera(t, 900, 0.6); madera(t + 0.06, 1100, 0.6);
      golpe(t + 0.12, { frec: 1400, q: 0.8, pico: 0.25, caida: 0.08 });
      campana(t + 0.16, 2637, 0.28); campana(t + 0.16, 3520, 0.2);
    },
    empate: (t) => { marimba(t, 523); marimba(t + 0.16, 523); },
    perdio: (t) => { marimba(t, 392); marimba(t + 0.17, 330); marimba(t + 0.34, 262, 0.5); },
  };

  function tocar(nombre) {
    if (!efectosOn || !EFECTOS[nombre]) return;
    const c = contexto();
    if (!c) return;
    // un botón que dispara otro botón por código no debe sonar dos veces
    const ahora = performance.now();
    if (nombre === ultimo.nombre && ahora - ultimo.t < 70) return;
    ultimo = { nombre, t: ahora };
    try { EFECTOS[nombre](c.currentTime + 0.005); } catch (e) { /* si algo falla, el juego sigue sin sonido */ }
  }

  // ------------------------------------------------------------ música (opcional)
  function arrancarMusica() {
    if (!musica || !musicaOn || !musica.paused) return;
    musica.play().catch(() => { /* el navegador todavía no deja; se reintenta en el próximo clic */ });
  }

  function iniciar() {
    const bEf = document.getElementById("btn-efectos");
    const bMu = document.getElementById("btn-musica");
    const pintar = () => {
      bEf.textContent = efectosOn ? "🔊 Efectos" : "🔇 Efectos";
      bEf.classList.toggle("apagado", !efectosOn);
      bMu.textContent = musicaOn ? "♪ Música" : "♪ Música (apagada)";
      bMu.classList.toggle("apagado", !musicaOn);
    };
    bEf.dataset.sonido = "ninguno";
    bMu.dataset.sonido = "ninguno";
    bEf.onclick = () => { efectosOn = !efectosOn; guardar("efectos", efectosOn); pintar(); tocar("click"); };
    bMu.onclick = () => {
      musicaOn = !musicaOn; guardar("musica", musicaOn); pintar(); tocar("click");
      if (musicaOn) arrancarMusica(); else if (musica) musica.pause();
    };
    pintar();

    // Clic de madera en todos los botones. Un botón puede pedir otro sonido con data-sonido="..." o ninguno.
    document.addEventListener("click", (e) => {
      const b = e.target.closest("button");
      if (b && !b.disabled && b.dataset.sonido !== "ninguno") tocar(b.dataset.sonido || "click");
      arrancarMusica();
    }, true);

    // La música solo aparece si alguien puso el archivo.
    fetch("audio/musica.mp3", { method: "HEAD" }).then((r) => {
      if (!r.ok) return;
      musica = new Audio("audio/musica.mp3");
      musica.loop = true;
      musica.volume = 0.22;
      bMu.hidden = false;
    }).catch(() => {});
  }

  return { tocar, iniciar };
})();
