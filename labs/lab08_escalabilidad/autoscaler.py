"""Laboratorio 08: escalabilidad y elasticidad.

- Fórmula del Horizontal Pod Autoscaler (HPA) de Kubernetes.
- Simulación de capacidad fija (escalado vertical/sobreaprovisionamiento)
  frente a capacidad elástica (escalado horizontal reactivo).
- Leyes de Amdahl y Gustafson para analizar límites de la escalabilidad.

Ejecutar: python autoscaler.py
"""

from __future__ import annotations

import math
from dataclasses import dataclass


def replicas_deseadas(actuales: int, metrica_actual: float, metrica_objetivo: float,
                      minimo: int = 1, maximo: int = 10, tolerancia: float = 0.1) -> int:
    """desired = ceil(current * currentMetric / targetMetric), con tolerancia y límites."""
    if actuales <= 0 or metrica_objetivo <= 0:
        raise ValueError("Las réplicas actuales y la métrica objetivo deben ser positivas.")
    razon = metrica_actual / metrica_objetivo
    if abs(razon - 1.0) <= tolerancia:
        deseadas = actuales
    else:
        deseadas = math.ceil(actuales * razon)
    return max(minimo, min(maximo, deseadas))


def speedup_amdahl(fraccion_paralela: float, procesadores: int) -> float:
    if not 0 <= fraccion_paralela <= 1 or procesadores < 1:
        raise ValueError("Parámetros fuera de rango.")
    return 1 / ((1 - fraccion_paralela) + fraccion_paralela / procesadores)


def speedup_gustafson(fraccion_paralela: float, procesadores: int) -> float:
    if not 0 <= fraccion_paralela <= 1 or procesadores < 1:
        raise ValueError("Parámetros fuera de rango.")
    return (1 - fraccion_paralela) + fraccion_paralela * procesadores


@dataclass
class ResultadoSimulacion:
    estrategia: str
    replicas_por_paso: list[int]
    solicitudes_perdidas: float
    replica_horas: float

    @property
    def costo(self) -> float:
        """Costo relativo: 1 unidad por réplica por paso."""
        return self.replica_horas


def simular(carga_rps: list[float], capacidad_por_replica: float, estrategia: str,
            replicas_fijas: int = 4, minimo: int = 1, maximo: int = 10,
            utilizacion_objetivo: float = 0.7, retardo_pasos: int = 1) -> ResultadoSimulacion:
    """Simula una curva de carga.

    estrategia "fija": siempre replicas_fijas.
    estrategia "elastica": HPA sobre utilización, aplicando la decisión con retardo.
    """
    replicas = replicas_fijas if estrategia == "fija" else minimo
    historial, perdidas = [], 0.0
    pendientes: list[int] = []
    for rps in carga_rps:
        capacidad = replicas * capacidad_por_replica
        perdidas += max(0.0, rps - capacidad)
        historial.append(replicas)
        if estrategia == "elastica":
            utilizacion = rps / capacidad if capacidad else float("inf")
            pendientes.append(replicas_deseadas(replicas, utilizacion, utilizacion_objetivo,
                                                minimo, maximo))
            if len(pendientes) > retardo_pasos:
                replicas = pendientes.pop(0)
    return ResultadoSimulacion(estrategia, historial, perdidas, float(sum(historial)))


def curva_diaria() -> list[float]:
    """24 pasos (horas) de solicitudes por segundo de un kiosco comunitario."""
    return [5, 4, 3, 3, 4, 8, 20, 45, 70, 85, 90, 80, 75, 70, 65, 60, 55, 50, 40, 30, 20, 12, 8, 6]


def main() -> None:
    print("HPA: 3 réplicas al 90% con objetivo 60% ->", replicas_deseadas(3, 90, 60))
    for n in (1, 2, 4, 8, 16, 64):
        print(f"N={n:3}  Amdahl(p=0.9)={speedup_amdahl(0.9, n):6.2f}  "
              f"Gustafson(p=0.9)={speedup_gustafson(0.9, n):6.2f}")
    carga = curva_diaria()
    escenarios = [
        ("fija (pico)", simular(carga, 15, "fija", replicas_fijas=6)),
        ("fija (media)", simular(carga, 15, "fija", replicas_fijas=4)),
        ("elastica reactiva", simular(carga, 15, "elastica", minimo=2, utilizacion_objetivo=0.6)),
        ("elastica sin retardo", simular(carga, 15, "elastica", minimo=2,
                                         utilizacion_objetivo=0.6, retardo_pasos=0)),
    ]
    for nombre, r in escenarios:
        print(f"{nombre:22} costo={r.costo:5.0f} réplica-hora perdidas={r.solicitudes_perdidas:6.1f} "
              f"réplicas={r.replicas_por_paso}")


if __name__ == "__main__":
    main()
