"""Laboratorio 08: prueba de carga concurrente con la biblioteca estándar.

Uso:
    python prueba_carga.py --url http://localhost:8080/_stcore/health --solicitudes 200 --concurrencia 20
"""

from __future__ import annotations

import argparse
import statistics
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor


def _una_solicitud(url: str, timeout: float) -> tuple[bool, float]:
    inicio = time.perf_counter()
    try:
        with urllib.request.urlopen(url, timeout=timeout) as respuesta:
            respuesta.read()
            ok = 200 <= respuesta.status < 400
    except OSError:
        ok = False
    return ok, time.perf_counter() - inicio


def percentil(valores: list[float], p: float) -> float:
    if not valores:
        return 0.0
    ordenados = sorted(valores)
    indice = min(len(ordenados) - 1, max(0, round(p / 100 * (len(ordenados) - 1))))
    return ordenados[indice]


def ejecutar(url: str, solicitudes: int, concurrencia: int, timeout: float = 10.0) -> dict[str, float]:
    inicio = time.perf_counter()
    with ThreadPoolExecutor(max_workers=concurrencia) as pool:
        resultados = list(pool.map(lambda _: _una_solicitud(url, timeout), range(solicitudes)))
    duracion = time.perf_counter() - inicio
    latencias = [lat for ok, lat in resultados if ok]
    errores = sum(1 for ok, _ in resultados if not ok)
    return {
        "solicitudes": solicitudes,
        "errores": errores,
        "rps": solicitudes / duracion if duracion else 0.0,
        "p50_ms": percentil(latencias, 50) * 1000,
        "p95_ms": percentil(latencias, 95) * 1000,
        "media_ms": (statistics.fmean(latencias) * 1000) if latencias else 0.0,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://localhost:8080/_stcore/health")
    parser.add_argument("--solicitudes", type=int, default=200)
    parser.add_argument("--concurrencia", type=int, default=20)
    args = parser.parse_args()
    for clave, valor in ejecutar(args.url, args.solicitudes, args.concurrencia).items():
        print(f"{clave:12} {valor:10.2f}")


if __name__ == "__main__":
    main()
