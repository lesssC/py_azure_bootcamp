"""Laboratorio 07: exportador de métricas Prometheus del kiosco chambaYA.

Genera tickets con la misma lógica local de la aplicación (sin Azure) y publica:

- chambaya_tickets_total{habilidad}        (Counter)
- chambaya_ticket_latencia_segundos         (Histogram)
- chambaya_usuarios_activos                 (Gauge)
- chambaya_catalogo_ofertas                 (Gauge)

Ejecutar: python exporter.py   ->   http://localhost:8000/metrics
"""

from __future__ import annotations

import os
import random
import sys
import time
from pathlib import Path

from prometheus_client import Counter, Gauge, Histogram, start_http_server

# Reutiliza el código de la aplicación (src/) para que las métricas sean reales.
SRC = os.getenv("CHAMBAYA_SRC") or str(Path(__file__).resolve().parents[2] / "src")
sys.path.insert(0, SRC)

from services.catalog import MOCK_OFFERS  # noqa: E402
from services.matching import _ticket_local  # noqa: E402

HABILIDADES = ["pintura", "cocina", "electricidad", "ventas", "limpieza"]

TICKETS = Counter("chambaya_tickets_total", "Tickets generados", ["habilidad"])
LATENCIA = Histogram(
    "chambaya_ticket_latencia_segundos", "Tiempo para generar un ticket",
    buckets=(0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5),
)
USUARIOS = Gauge("chambaya_usuarios_activos", "Personas usando el kiosco")
CATALOGO = Gauge("chambaya_catalogo_ofertas", "Ofertas activas en el catálogo")


def generar_ticket(habilidad: str) -> str:
    with LATENCIA.time():
        time.sleep(random.uniform(0.005, 0.3))  # simula la llamada al agente
        ticket = _ticket_local(habilidad, MOCK_OFFERS)
    TICKETS.labels(habilidad=habilidad).inc()
    return ticket


def main() -> None:
    puerto = int(os.getenv("EXPORTER_PORT", "8000"))
    start_http_server(puerto)
    CATALOGO.set(len(MOCK_OFFERS))
    print(f"Métricas en http://0.0.0.0:{puerto}/metrics")
    while True:
        USUARIOS.set(random.randint(0, 12))
        generar_ticket(random.choice(HABILIDADES))
        time.sleep(float(os.getenv("EXPORTER_INTERVAL", "1")))


if __name__ == "__main__":
    main()
