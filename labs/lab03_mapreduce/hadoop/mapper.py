#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Mapper para Hadoop Streaming: emite "distrito<TAB>1" por cada oferta del CSV.

Compatible con Python 2.7 (imagen oficial apache/hadoop:3, CentOS 7) y Python 3.

Prueba local (equivalente a Hadoop):
    python mapper.py < ../datos/ofertas_muestra.csv | sort | python reducer.py
"""

import csv
import sys

COLUMNA_DISTRITO = 4


def sin_bom(texto):
    """Quita el BOM que Windows PowerShell antepone al usar tuberías."""
    if isinstance(texto, type(u"")):
        return texto.replace(u"﻿", u"")
    return texto.replace(b"\xef\xbb\xbf", b"")


def main():
    if hasattr(sys.stdin, "reconfigure"):  # Python 3: leer UTF-8 en cualquier sistema operativo
        sys.stdin.reconfigure(encoding="utf-8-sig")
    for numero, fila in enumerate(csv.reader(sys.stdin)):
        if not fila:
            continue
        if numero == 0 and sin_bom(fila[0]) == "id":  # cabecera
            continue
        sys.stdout.write("%s\t1\n" % fila[COLUMNA_DISTRITO])


if __name__ == "__main__":
    main()
