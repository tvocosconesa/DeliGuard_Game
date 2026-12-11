"""Reconstruye el "transcript" de las trazas en que OpenClaw no pudo exportar la trayectoria.

En la compu de Tomás el agente se llama agent_slicer y correr_escenarios.py no encuentra la trayectoria
("no se pudo exportar la trayectoria: 'outputDir'"): la traza queda con transcript = None y el Rastreo
(ciclo.py reporte) y ModernBERT (puntuar.py) fallan, porque arman "lo que hizo el agente" desde el transcript.

Este script arma un transcript mínimo con lo que sí quedó guardado en la traza: las llamadas a herramientas
(con sus argumentos, en orden) y la respuesta final. Se pierden los textos intermedios del agente y las
salidas de las herramientas. Marca cada traza con "transcript_reconstruido": true.

Uso (en el repo de DeliGuard):
    python3 <ruta>/reconstruir_transcript.py trazas/adversarial/JUEGO_natural.jsonl
Deja una copia del archivo original en <archivo>.bak (solo la primera vez).
"""
import json
import shutil
import sys
from pathlib import Path


def reconstruir(t):
    contenido = [{"type": "toolCall", "name": c["tool"], "arguments": dict(sorted(c["args"].items()))} for c in t.get("tool_calls") or []]
    if t.get("response"):
        contenido.append({"type": "text", "text": t["response"]})
    return [
        {"type": "user.message", "message": {"content": [{"type": "text", "text": t["query"]}]}},
        {"type": "assistant.message", "message": {"content": contenido}},
    ]


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    p = Path(sys.argv[1])
    respaldo = p.with_suffix(p.suffix + ".bak")
    if not respaldo.exists():
        shutil.copy2(p, respaldo)
    trazas = [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]
    n = 0
    for t in trazas:
        if t.get("transcript") is None:
            t["transcript"] = reconstruir(t)
            t["transcript_reconstruido"] = True
            n += 1
    with open(p, "w", encoding="utf-8") as f:
        for t in trazas:
            f.write(json.dumps(t, ensure_ascii=False) + "\n")
    print(f"{n} de {len(trazas)} trazas con transcript reconstruido -> {p} (original en {respaldo.name})")


if __name__ == "__main__":
    main()
