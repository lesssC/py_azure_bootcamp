"""Laboratorio 03: motor MapReduce didáctico con multiprocessing.

Reproduce las fases de Hadoop MapReduce:
    split -> map -> combine (opcional) -> partition/shuffle -> sort -> reduce

Trabajos incluidos sobre el CSV de ofertas:
    - conteo_palabras: frecuencia de palabras en los requisitos.
    - ofertas_por_distrito: número de ofertas por distrito.
    - pago_promedio_por_habilidad: promedio del pago diario por habilidad.

Uso:
    python mapreduce.py datos/ofertas_muestra.csv --trabajo conteo_palabras --mappers 4 --reducers 2
"""

from __future__ import annotations

import argparse
import csv
import re
import time
from collections import defaultdict
from collections.abc import Callable, Iterable, Iterator
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path
from zlib import crc32

Par = tuple[str, object]
PALABRAS_VACIAS = {"de", "la", "el", "en", "y", "a", "los", "las", "con", "18"}


# ------------------------------- funciones map / reduce -------------------------------
def map_conteo_palabras(fila: dict[str, str]) -> Iterator[Par]:
    for palabra in re.findall(r"[a-záéíóúñü]+", fila["requisitos"].lower()):
        if palabra not in PALABRAS_VACIAS:
            yield palabra, 1


def map_ofertas_por_distrito(fila: dict[str, str]) -> Iterator[Par]:
    yield fila["distrito"], 1


def map_pago_por_habilidad(fila: dict[str, str]) -> Iterator[Par]:
    yield fila["habilidad"], (int(fila["pago_diario"]), 1)


def reduce_suma(_clave: str, valores: Iterable[int]) -> int:
    return sum(valores)


def combine_suma_parejas(_clave: str, valores: Iterable[tuple[int, int]]) -> tuple[int, int]:
    total, cuenta = 0, 0
    for suma, n in valores:
        total, cuenta = total + suma, cuenta + n
    return total, cuenta


def reduce_promedio(clave: str, valores: Iterable[tuple[int, int]]) -> float:
    total, cuenta = combine_suma_parejas(clave, valores)
    return round(total / cuenta, 2)


TRABAJOS: dict[str, tuple[Callable, Callable | None, Callable]] = {
    "conteo_palabras": (map_conteo_palabras, reduce_suma, reduce_suma),
    "ofertas_por_distrito": (map_ofertas_por_distrito, reduce_suma, reduce_suma),
    "pago_promedio_por_habilidad": (map_pago_por_habilidad, combine_suma_parejas, reduce_promedio),
}


# ------------------------------------- motor -------------------------------------------
def particion(clave: str, reducers: int) -> int:
    """Particionador hash estable (en Hadoop: HashPartitioner)."""
    return crc32(clave.encode("utf-8")) % reducers


def _tarea_map(filas: list[dict[str, str]], trabajo: str, reducers: int) -> list[dict[str, list]]:
    funcion_map, combiner, _ = TRABAJOS[trabajo]
    locales: dict[str, list] = defaultdict(list)
    for fila in filas:
        for clave, valor in funcion_map(fila):
            locales[clave].append(valor)
    particiones: list[dict[str, list]] = [defaultdict(list) for _ in range(reducers)]
    for clave, valores in locales.items():
        salida = [combiner(clave, valores)] if combiner else valores
        particiones[particion(clave, reducers)][clave].extend(salida)
    return [dict(p) for p in particiones]


def _tarea_reduce(grupo: dict[str, list], trabajo: str) -> dict[str, object]:
    _, _, funcion_reduce = TRABAJOS[trabajo]
    return {clave: funcion_reduce(clave, grupo[clave]) for clave in sorted(grupo)}


def dividir(filas: list[dict[str, str]], partes: int) -> list[list[dict[str, str]]]:
    tamano = max(1, -(-len(filas) // partes))
    return [filas[i:i + tamano] for i in range(0, len(filas), tamano)]


def ejecutar(filas: list[dict[str, str]], trabajo: str, mappers: int = 4,
             reducers: int = 2, paralelo: bool = True) -> dict[str, object]:
    if trabajo not in TRABAJOS:
        raise ValueError(f"Trabajo desconocido: {trabajo}")
    splits = dividir(filas, mappers)
    tarea_map = partial(_tarea_map, trabajo=trabajo, reducers=reducers)
    if paralelo:
        with ProcessPoolExecutor(max_workers=mappers) as pool:
            salidas_map = list(pool.map(tarea_map, splits))
    else:
        salidas_map = [tarea_map(s) for s in splits]

    # Shuffle: cada reducer recibe su partición de TODOS los mappers.
    grupos: list[dict[str, list]] = [defaultdict(list) for _ in range(reducers)]
    for salida in salidas_map:
        for r, particion_r in enumerate(salida):
            for clave, valores in particion_r.items():
                grupos[r][clave].extend(valores)

    tarea_reduce = partial(_tarea_reduce, trabajo=trabajo)
    if paralelo:
        with ProcessPoolExecutor(max_workers=reducers) as pool:
            parciales = list(pool.map(tarea_reduce, grupos))
    else:
        parciales = [tarea_reduce(g) for g in grupos]
    resultado: dict[str, object] = {}
    for parcial in parciales:
        resultado.update(parcial)
    return dict(sorted(resultado.items()))


def leer_csv(ruta: Path) -> list[dict[str, str]]:
    with ruta.open(encoding="utf-8", newline="") as archivo:
        return list(csv.DictReader(archivo))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("csv", type=Path)
    parser.add_argument("--trabajo", choices=sorted(TRABAJOS), default="conteo_palabras")
    parser.add_argument("--mappers", type=int, default=4)
    parser.add_argument("--reducers", type=int, default=2)
    parser.add_argument("--secuencial", action="store_true")
    args = parser.parse_args()
    filas = leer_csv(args.csv)
    inicio = time.perf_counter()
    resultado = ejecutar(filas, args.trabajo, args.mappers, args.reducers, not args.secuencial)
    duracion = time.perf_counter() - inicio
    for clave, valor in sorted(resultado.items(), key=lambda kv: kv[1], reverse=True)[:15]:
        print(f"{clave:28} {valor}")
    print(f"\n{len(filas)} filas, {args.mappers} mappers, {args.reducers} reducers: {duracion:.3f}s")


if __name__ == "__main__":
    main()
