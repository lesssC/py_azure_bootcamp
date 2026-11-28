"""Laboratorio 07: una base de datos de series temporales mínima.

Implementa las ideas centrales de Prometheus/InfluxDB a escala didáctica:
series identificadas por nombre + etiquetas, inserción en orden de tiempo,
consultas por rango, agregación (downsampling), rate() de contadores
y retención.
"""

from __future__ import annotations

import bisect
from collections import defaultdict
from statistics import fmean

Etiquetas = tuple[tuple[str, str], ...]


def clave_serie(nombre: str, etiquetas: dict[str, str] | None = None) -> tuple[str, Etiquetas]:
    return nombre, tuple(sorted((etiquetas or {}).items()))


class TSDB:
    def __init__(self, retencion_segundos: float | None = None) -> None:
        self.retencion = retencion_segundos
        self._tiempos: dict[tuple[str, Etiquetas], list[float]] = defaultdict(list)
        self._valores: dict[tuple[str, Etiquetas], list[float]] = defaultdict(list)

    def insertar(self, nombre: str, valor: float, instante: float,
                 etiquetas: dict[str, str] | None = None) -> None:
        clave = clave_serie(nombre, etiquetas)
        tiempos = self._tiempos[clave]
        if tiempos and instante < tiempos[-1]:
            raise ValueError("Las muestras deben insertarse en orden temporal (append-only).")
        tiempos.append(instante)
        self._valores[clave].append(valor)
        self._aplicar_retencion(clave, instante)

    def _aplicar_retencion(self, clave, ahora: float) -> None:
        if self.retencion is None:
            return
        corte = bisect.bisect_left(self._tiempos[clave], ahora - self.retencion)
        if corte:
            del self._tiempos[clave][:corte]
            del self._valores[clave][:corte]

    def series(self, nombre: str) -> list[dict[str, str]]:
        return [dict(et) for (n, et) in self._tiempos if n == nombre]

    def rango(self, nombre: str, inicio: float, fin: float,
              etiquetas: dict[str, str] | None = None) -> list[tuple[float, float]]:
        clave = clave_serie(nombre, etiquetas)
        tiempos, valores = self._tiempos.get(clave, []), self._valores.get(clave, [])
        a = bisect.bisect_left(tiempos, inicio)
        b = bisect.bisect_right(tiempos, fin)
        return list(zip(tiempos[a:b], valores[a:b]))

    def downsample(self, nombre: str, inicio: float, fin: float, paso: float,
                   agregacion: str = "avg", etiquetas: dict[str, str] | None = None
                   ) -> list[tuple[float, float]]:
        funciones = {"avg": fmean, "max": max, "min": min, "sum": sum}
        if agregacion not in funciones:
            raise ValueError(f"Agregación no soportada: {agregacion}")
        cubetas: dict[float, list[float]] = defaultdict(list)
        for t, v in self.rango(nombre, inicio, fin, etiquetas):
            cubetas[inicio + ((t - inicio) // paso) * paso].append(v)
        return [(t, funciones[agregacion](vs)) for t, vs in sorted(cubetas.items())]

    def rate(self, nombre: str, inicio: float, fin: float,
             etiquetas: dict[str, str] | None = None) -> float:
        """Incremento por segundo de un contador, tolerando reinicios (como PromQL rate)."""
        muestras = self.rango(nombre, inicio, fin, etiquetas)
        if len(muestras) < 2:
            return 0.0
        incremento = 0.0
        for (_, anterior), (_, actual) in zip(muestras, muestras[1:]):
            incremento += actual - anterior if actual >= anterior else actual
        return incremento / (muestras[-1][0] - muestras[0][0])
