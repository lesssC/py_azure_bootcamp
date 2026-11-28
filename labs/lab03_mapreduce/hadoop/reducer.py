#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Reducer para Hadoop Streaming: suma los valores de claves consecutivas.

Hadoop entrega la salida del mapper ordenada por clave, así que basta con
detectar el cambio de clave. Compatible con Python 2.7 y Python 3.
"""

import sys


def main():
    if hasattr(sys.stdin, "reconfigure"):  # Python 3: ignora un BOM inicial (Windows PowerShell)
        sys.stdin.reconfigure(encoding="utf-8-sig")
    clave_actual, total = None, 0
    for linea in sys.stdin:
        clave, _, valor = linea.rstrip("\r\n").partition("\t")
        if not valor:
            continue
        if clave != clave_actual:
            if clave_actual is not None:
                sys.stdout.write("%s\t%d\n" % (clave_actual, total))
            clave_actual, total = clave, 0
        total += int(valor)
    if clave_actual is not None:
        sys.stdout.write("%s\t%d\n" % (clave_actual, total))


if __name__ == "__main__":
    main()
