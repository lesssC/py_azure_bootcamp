"""Laboratorio 01: inspecciona los recursos que el kernel asigna a un contenedor.

Lee directamente la interfaz cgroup v2 y /proc, que es lo que Docker,
containerd y Kubernetes configuran al aplicar --cpus, --memory, volúmenes y redes.

Uso dentro de un contenedor:
    docker run --rm --cpus 0.5 --memory 256m -v "${PWD}/labs/lab01_contenedores:/lab" \
        python:3.11-slim python /lab/inspeccion.py
"""

from __future__ import annotations

import json
import os
import shutil
import socket
from pathlib import Path

CGROUP = Path("/sys/fs/cgroup")


def _leer(ruta: Path) -> str | None:
    try:
        return ruta.read_text().strip()
    except OSError:
        return None


def limite_cpu(cgroup: Path = CGROUP) -> float | None:
    """cpu.max = "<quota> <period>"; vCPU = quota / period ("max" = sin límite)."""
    valor = _leer(cgroup / "cpu.max")
    if not valor:
        return None
    quota, periodo = valor.split()
    return None if quota == "max" else round(int(quota) / int(periodo), 3)


def limite_memoria(cgroup: Path = CGROUP) -> int | None:
    valor = _leer(cgroup / "memory.max")
    return None if valor in (None, "max") else int(valor)


def memoria_en_uso(cgroup: Path = CGROUP) -> int | None:
    valor = _leer(cgroup / "memory.current")
    return int(valor) if valor else None


def limite_pids(cgroup: Path = CGROUP) -> int | None:
    valor = _leer(cgroup / "pids.max")
    return None if valor in (None, "max") else int(valor)


def interfaces_red() -> dict[str, str]:
    resultado = {}
    for linea in (_leer(Path("/proc/net/fib_trie")) or "").splitlines():
        linea = linea.strip()
        if linea.startswith("|-- ") and not linea.endswith(("0.0.0.0", ".255")):
            resultado.setdefault("ips", "")
            ip = linea[4:]
            if ip not in resultado["ips"].split():
                resultado["ips"] = (resultado["ips"] + " " + ip).strip()
    resultado["hostname"] = socket.gethostname()
    return resultado


def disco(ruta: str = "/") -> dict[str, int]:
    uso = shutil.disk_usage(ruta)
    return {"total": uso.total, "usado": uso.used, "libre": uso.free}


def montajes() -> list[str]:
    lineas = (_leer(Path("/proc/self/mounts")) or "").splitlines()
    return [f"{p[1]} ({p[2]})" for p in (l.split() for l in lineas)
            if p[2] in {"overlay", "ext4", "9p", "fakeowner", "tmpfs", "xfs", "virtiofs"}
            and not p[1].startswith(("/proc", "/sys", "/dev"))]


def informe() -> dict[str, object]:
    return {
        "pid_1": _leer(Path("/proc/1/comm")),
        "pid_propio": os.getpid(),
        "cpus_visibles": os.cpu_count(),
        "limite_cpu_vcpu": limite_cpu(),
        "limite_memoria_bytes": limite_memoria(),
        "memoria_en_uso_bytes": memoria_en_uso(),
        "limite_pids": limite_pids(),
        "red": interfaces_red(),
        "disco_raiz": disco("/"),
        "montajes": montajes(),
        "usuario_uid": os.getuid() if hasattr(os, "getuid") else None,
    }


if __name__ == "__main__":
    print(json.dumps(informe(), indent=2, ensure_ascii=False))
