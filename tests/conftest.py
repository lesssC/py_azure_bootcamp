"""Configuración común: rutas de la aplicación y de cada laboratorio."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
SRC = RAIZ / "src"
LABS = RAIZ / "labs"

for ruta in [SRC, *sorted(p for p in LABS.iterdir() if p.is_dir())]:
    sys.path.insert(0, str(ruta))

# Las pruebas nunca deben tocar Azure: se fuerzan los modos demo/locales.
for variable in ("AZURE_SQL_CONNECTIONSTRING", "AZURE_SQL_SERVER", "AZURE_OPENAI_ENDPOINT",
                 "AZURE_OPENAI_DEPLOYMENT", "AZURE_KEY_VAULT_URL", "DOCUMENT_INTELLIGENCE_ENDPOINT"):
    os.environ.pop(variable, None)


def docker_disponible() -> bool:
    if not shutil.which("docker"):
        return False
    return subprocess.run(["docker", "info"], capture_output=True).returncode == 0


@pytest.fixture(scope="session")
def raiz() -> Path:
    return RAIZ


def pytest_collection_modifyitems(config, items):
    if docker_disponible():
        return
    saltar = pytest.mark.skip(reason="Docker no está disponible")
    for item in items:
        if "docker" in item.keywords:
            item.add_marker(saltar)
