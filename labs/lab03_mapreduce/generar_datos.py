"""Laboratorio 03: genera un conjunto de ofertas sintéticas tipo chambaYA.

Uso: python generar_datos.py --filas 200000 --salida datos/ofertas_grande.csv
La semilla fija hace que los resultados sean reproducibles entre estudiantes.
"""

from __future__ import annotations

import argparse
import csv
import random
from pathlib import Path

DISTRITOS = ["Ate", "Carabayllo", "Comas", "Pachacamac", "Puente Piedra",
             "San Juan de Lurigancho", "Villa El Salvador", "Ventanilla"]
FUENTES = ["Bodega / Mercado", "Pyme local", "CETPRO", "Parroquia", "Municipalidad"]
OFICIOS = {
    "pintura": ["Ayudante de pintura", "Pintor de fachadas", "Empastador de drywall"],
    "cocina": ["Asistente de cocina", "Ayudante de menú", "Pastelero aprendiz"],
    "electricidad": ["Taller de electricidad", "Ayudante electricista", "Instalador de luminarias"],
    "ventas": ["Promotor de ventas", "Vendedor de mercado", "Repartidor con ventas"],
    "limpieza": ["Operario de limpieza", "Limpieza de oficinas", "Lavado de vehículos"],
    "construccion": ["Peón de obra", "Ayudante de albañil", "Encofrador aprendiz"],
}
REQUISITOS = ["sin experiencia", "ganas de trabajar", "horario de mañanas", "mayores de 18 años",
              "trabajo en equipo", "experiencia práctica", "disponibilidad inmediata",
              "fines de semana", "taller gratuito", "medio tiempo"]
CAMPOS = ["id", "titulo", "habilidad", "fuente", "distrito", "requisitos", "pago_diario"]


def generar(filas: int, semilla: int = 2026):
    aleatorio = random.Random(semilla)
    for i in range(1, filas + 1):
        habilidad = aleatorio.choice(list(OFICIOS))
        yield {
            "id": i,
            "titulo": aleatorio.choice(OFICIOS[habilidad]),
            "habilidad": habilidad,
            "fuente": aleatorio.choice(FUENTES),
            "distrito": aleatorio.choice(DISTRITOS),
            "requisitos": ", ".join(aleatorio.sample(REQUISITOS, k=aleatorio.randint(1, 3))),
            "pago_diario": aleatorio.randrange(40, 121, 5),
        }


def escribir_csv(ruta: Path, filas: int, semilla: int = 2026) -> Path:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with ruta.open("w", newline="", encoding="utf-8") as archivo:
        escritor = csv.DictWriter(archivo, fieldnames=CAMPOS)
        escritor.writeheader()
        escritor.writerows(generar(filas, semilla))
    return ruta


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--filas", type=int, default=200)
    parser.add_argument("--salida", type=Path,
                        default=Path(__file__).with_name("datos") / "ofertas_muestra.csv")
    parser.add_argument("--semilla", type=int, default=2026)
    args = parser.parse_args()
    print("Escrito:", escribir_csv(args.salida, args.filas, args.semilla))


if __name__ == "__main__":
    main()
