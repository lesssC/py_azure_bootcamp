"""Laboratorio 04: plan de direccionamiento IP para redes virtuales en la nube.

- Lee las VNet/subredes declaradas en los archivos Bicep del repositorio.
- Calcula hosts utilizables (Azure reserva 5 direcciones por subred).
- Detecta solapamientos que impedirían un peering o una VPN.

Ejecutar: python plan_direccionamiento.py
"""

from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
RESERVADAS_AZURE = 5  # red, gateway, 2 DNS de Azure y broadcast


@dataclass(frozen=True)
class Subred:
    vnet: str
    nombre: str
    red: ipaddress.IPv4Network

    @property
    def hosts_utilizables(self) -> int:
        return max(0, self.red.num_addresses - RESERVADAS_AZURE)


def hosts_utilizables(prefijo: str) -> int:
    return max(0, ipaddress.ip_network(prefijo).num_addresses - RESERVADAS_AZURE)


def dividir(prefijo: str, nuevo_prefijo: int) -> list[str]:
    return [str(r) for r in ipaddress.ip_network(prefijo).subnets(new_prefix=nuevo_prefijo)]


def solapamientos(redes: dict[str, str]) -> list[tuple[str, str]]:
    elementos = [(n, ipaddress.ip_network(p)) for n, p in redes.items()]
    conflictos = []
    for i, (a, red_a) in enumerate(elementos):
        for b, red_b in elementos[i + 1:]:
            if red_a.overlaps(red_b):
                conflictos.append((a, b))
    return conflictos


def validar_vnet(espacio: str, subredes: dict[str, str]) -> list[str]:
    """Devuelve errores: subredes fuera del espacio o solapadas entre sí."""
    errores = []
    red = ipaddress.ip_network(espacio)
    for nombre, prefijo in subredes.items():
        if not ipaddress.ip_network(prefijo).subnet_of(red):
            errores.append(f"{nombre} ({prefijo}) está fuera de {espacio}")
    errores += [f"{a} se solapa con {b}" for a, b in solapamientos(subredes)]
    return errores


def subredes_bicep_repositorio() -> tuple[str, dict[str, str]]:
    """Extrae el espacio y subredes de bicep/modules/resources.bicep."""
    texto = (RAIZ / "bicep" / "modules" / "resources.bicep").read_text(encoding="utf-8")
    espacio = re.search(r"addressPrefixes:\s*\[\s*'([^']+)'", texto).group(1)
    subredes = {}
    for bloque in re.finditer(r"name:\s*'(snet-[\w-]+)'.*?addressPrefix:\s*'([^']+)'", texto, re.S):
        subredes[bloque.group(1)] = bloque.group(2)
    return espacio, subredes


def main() -> None:
    espacio, subredes = subredes_bicep_repositorio()
    print(f"VNet chambaYA {espacio}: {ipaddress.ip_network(espacio).num_addresses} direcciones")
    for nombre, prefijo in subredes.items():
        print(f"  {nombre:10} {prefijo:15} hosts utilizables={hosts_utilizables(prefijo)}")
    print("Errores:", validar_vnet(espacio, subredes) or "ninguno")

    plan = {"vnet-redsosten": espacio, "vnet-hub-lab04": "10.100.0.0/16",
            "vnet-spoke-lab04": "10.1.0.0/16", "vnet-lab05": "10.50.0.0/16",
            "onprem": "192.168.0.0/16"}
    print("Solapamientos en el plan hub-spoke:", solapamientos(plan) or "ninguno")
    print("Subredes /24 del hub (primeras 4):", dividir("10.100.0.0/16", 24)[:4])


if __name__ == "__main__":
    main()
