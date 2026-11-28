"""Pruebas de integración con Docker de los laboratorios 01, 02, 03, 07 y 08.

Ejecutar: python -m pytest -m docker -v      (tarda varios minutos la primera vez)
"""

import ast
import json
import subprocess
import time
import urllib.request

import pytest

pytestmark = pytest.mark.docker


def sh(*args, timeout=900, check=True):
    return subprocess.run(list(args), capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=timeout, check=check)


def esperar_http(url, contiene=None, intentos=60, pausa=2.0):
    ultimo = None
    for _ in range(intentos):
        try:
            with urllib.request.urlopen(url, timeout=5) as r:
                cuerpo = r.read().decode("utf-8", "replace")
                if contiene is None or contiene in cuerpo:
                    return cuerpo, dict(r.headers)
        except OSError as error:
            ultimo = error
        time.sleep(pausa)
    raise AssertionError(f"{url} no respondió como se esperaba: {ultimo}")


def test_lab01_limites_cgroup_en_contenedor(raiz):
    carpeta = raiz / "labs" / "lab01_contenedores"
    salida = sh("docker", "run", "--rm", "--cpus", "0.5", "--memory", "256m", "--pids-limit", "64",
                "-v", f"{carpeta}:/lab:ro", "python:3.11-slim", "python", "/lab/inspeccion.py").stdout
    informe = json.loads(salida)
    assert informe["limite_cpu_vcpu"] == 0.5
    assert informe["limite_memoria_bytes"] == 256 * 1024 * 1024
    assert informe["limite_pids"] == 64
    assert informe["pid_1"] == "python"  # aislamiento del espacio de nombres PID
    assert any(m.startswith("/lab") for m in informe["montajes"])


@pytest.fixture(scope="module")
def plataforma_lab02(raiz):
    compose = str(raiz / "labs" / "lab02_multicontenedor_k8s" / "docker-compose.yml")
    sh("docker", "compose", "-f", compose, "up", "-d", "--build", "--wait", timeout=1800)
    try:
        yield compose
    finally:
        sh("docker", "compose", "-f", compose, "down", "--remove-orphans", check=False)


def test_lab02_balanceo_entre_replicas(plataforma_lab02):
    cuerpo, _ = esperar_http("http://localhost:8080/_stcore/health", contiene="ok")
    assert cuerpo.strip() == "ok"
    upstreams = set()
    for _ in range(12):
        _, cabeceras = esperar_http("http://localhost:8080/_stcore/health")
        upstreams.add(cabeceras.get("X-Upstream"))
    assert len(upstreams) == 2, f"Se esperaban 2 réplicas distintas, hubo {upstreams}"
    html, _ = esperar_http("http://localhost:8080/")
    assert "<html" in html.lower()


def test_lab02_red_interna_sin_internet(plataforma_lab02):
    resultado = sh("docker", "compose", "-f", plataforma_lab02, "exec", "-T", "kiosco",
                   "curl", "-sS", "-m", "5", "https://mcr.microsoft.com", check=False)
    assert resultado.returncode != 0


def test_lab08_prueba_de_carga_sobre_lab02(plataforma_lab02):
    import prueba_carga
    esperar_http("http://localhost:8080/_stcore/health", contiene="ok")
    resultado = prueba_carga.ejecutar("http://localhost:8080/_stcore/health", 100, 10)
    assert resultado["errores"] == 0
    assert resultado["rps"] > 5


def test_lab03_spark_en_contenedor(raiz):
    carpeta = raiz / "labs" / "lab03_mapreduce"
    sh("docker", "build", "-q", "-f", str(carpeta / "Dockerfile.spark"), "-t", "lab03-spark", str(carpeta),
       timeout=1800)
    salida = sh("docker", "run", "--rm", "lab03-spark", timeout=600).stdout
    assert "Ofertas por distrito (DataFrame)" in salida
    assert "HashAggregate" in salida  # plan físico con shuffle
    distritos = ast.literal_eval(salida.split("Ofertas por distrito (DataFrame):")[1].splitlines()[0])
    assert sum(distritos.values()) == 200


def test_lab03_hadoop_streaming_real(raiz):
    carpeta = raiz / "labs" / "lab03_mapreduce"
    comando = ("hadoop jar /opt/hadoop/share/hadoop/tools/lib/hadoop-streaming-*.jar "
               "-input datos/ofertas_muestra.csv -output /tmp/salida "
               "-mapper 'python hadoop/mapper.py' -reducer 'python hadoop/reducer.py' "
               "> /tmp/log 2>&1 || (tail -20 /tmp/log; exit 1); cat /tmp/salida/part-*")
    salida = sh("docker", "run", "--rm", "-v", f"{carpeta}:/lab", "-w", "/lab", "apache/hadoop:3",
                "bash", "-c", comando, timeout=1800).stdout
    conteos = {k: int(v) for k, v in (l.split("\t") for l in salida.strip().splitlines())}
    assert len(conteos) == 8
    assert sum(conteos.values()) == 200


@pytest.fixture(scope="module")
def monitoreo_lab07(raiz):
    compose = str(raiz / "labs" / "lab07_monitoreo" / "docker-compose.yml")
    sh("docker", "compose", "-f", compose, "up", "-d", "--build", timeout=1800)
    try:
        yield compose
    finally:
        sh("docker", "compose", "-f", compose, "down", "--remove-orphans", check=False)


def test_lab07_prometheus_recolecta_metricas(monitoreo_lab07):
    esperar_http("http://localhost:8000/metrics", contiene="chambaya_tickets_total")
    consulta = "http://localhost:9090/api/v1/query?query=sum(chambaya_tickets_total)"
    for _ in range(30):
        cuerpo, _ = esperar_http(consulta)
        datos = json.loads(cuerpo)["data"]["result"]
        if datos and float(datos[0]["value"][1]) > 0:
            break
        time.sleep(2)
    else:
        raise AssertionError("Prometheus no registró tickets")
    reglas, _ = esperar_http("http://localhost:9090/api/v1/rules", contiene="LatenciaTicketAlta")
    assert "ExportadorCaido" in reglas


def test_lab07_grafana_con_tablero_provisionado(monitoreo_lab07):
    esperar_http("http://localhost:3000/api/health", contiene="ok")
    cuerpo, _ = esperar_http("http://localhost:3000/api/search?query=chambaYA", contiene="chambaya-lab07")
    assert "Laboratorio 07" in cuerpo
