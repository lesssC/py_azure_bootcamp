"""Pruebas unitarias de los laboratorios 03, 04, 06, 07, 08 y 09 (sin Docker ni Azure)."""

import subprocess
import sys
from collections import Counter

import pytest
import yaml

# ---------------------------------------------------------------- Lab 01
import inspeccion


def test_lab01_lee_cgroup_simulado(tmp_path):
    (tmp_path / "cpu.max").write_text("50000 100000\n")
    (tmp_path / "memory.max").write_text("268435456\n")
    (tmp_path / "pids.max").write_text("max\n")
    assert inspeccion.limite_cpu(tmp_path) == 0.5
    assert inspeccion.limite_memoria(tmp_path) == 256 * 1024 * 1024
    assert inspeccion.limite_pids(tmp_path) is None


# ---------------------------------------------------------------- Lab 02
def test_lab02_manifiestos_kubernetes(raiz):
    documentos = list(yaml.safe_load_all(
        (raiz / "labs/lab02_multicontenedor_k8s/k8s/chambaya.yaml").read_text(encoding="utf-8")))
    tipos = {d["kind"]: d for d in documentos}
    assert {"Namespace", "ConfigMap", "Secret", "Deployment", "Service",
            "HorizontalPodAutoscaler", "PodDisruptionBudget"} <= tipos.keys()
    despliegue = tipos["Deployment"]
    contenedor = despliegue["spec"]["template"]["spec"]["containers"][0]
    assert despliegue["spec"]["selector"]["matchLabels"] == despliegue["spec"]["template"]["metadata"]["labels"]
    assert tipos["Service"]["spec"]["selector"] == despliegue["spec"]["selector"]["matchLabels"]
    assert contenedor["resources"]["requests"]["cpu"] and contenedor["resources"]["limits"]["memory"]
    assert contenedor["readinessProbe"]["httpGet"]["path"] == "/_stcore/health"
    assert tipos["HorizontalPodAutoscaler"]["spec"]["scaleTargetRef"]["name"] == despliegue["metadata"]["name"]


def test_lab02_compose_valido(raiz):
    compose = yaml.safe_load((raiz / "labs/lab02_multicontenedor_k8s/docker-compose.yml").read_text(encoding="utf-8"))
    assert compose["services"]["kiosco"]["deploy"]["replicas"] == 2
    assert compose["networks"]["interna"]["internal"] is True
    assert "ports" not in compose["services"]["kiosco"], "Las réplicas no deben publicar puertos"


# ---------------------------------------------------------------- Lab 03
import generar_datos
import mapreduce


@pytest.fixture(scope="module")
def filas(tmp_path_factory):
    ruta = generar_datos.escribir_csv(tmp_path_factory.mktemp("datos") / "ofertas.csv", 1000)
    return mapreduce.leer_csv(ruta)


def test_lab03_mapreduce_igual_a_conteo_directo(filas):
    esperado = Counter(f["distrito"] for f in filas)
    assert mapreduce.ejecutar(filas, "ofertas_por_distrito", 4, 3, paralelo=False) == dict(sorted(esperado.items()))


def test_lab03_paralelo_igual_a_secuencial(filas):
    paralelo = mapreduce.ejecutar(filas, "conteo_palabras", 3, 2, paralelo=True)
    secuencial = mapreduce.ejecutar(filas, "conteo_palabras", 1, 1, paralelo=False)
    assert paralelo == secuencial


def test_lab03_promedio_con_combiner(filas):
    resultado = mapreduce.ejecutar(filas, "pago_promedio_por_habilidad", 5, 2, paralelo=False)
    pintura = [int(f["pago_diario"]) for f in filas if f["habilidad"] == "pintura"]
    assert resultado["pintura"] == round(sum(pintura) / len(pintura), 2)


def test_lab03_hadoop_streaming_local(raiz):
    carpeta = raiz / "labs/lab03_mapreduce"
    datos = (carpeta / "datos/ofertas_muestra.csv").read_text(encoding="utf-8")
    # El BOM inicial reproduce lo que envía Windows PowerShell 5.1 por una tubería.
    mapeado = subprocess.run([sys.executable, str(carpeta / "hadoop/mapper.py")], input=chr(0xFEFF) + datos,
                             capture_output=True, text=True, check=True, encoding="utf-8").stdout
    ordenado = "".join(sorted(mapeado.splitlines(keepends=True)))
    reducido = subprocess.run([sys.executable, str(carpeta / "hadoop/reducer.py")], input=ordenado,
                              capture_output=True, text=True, check=True, encoding="utf-8").stdout
    conteos = {k: int(v) for k, v in (l.split("\t") for l in reducido.splitlines())}
    assert sum(conteos.values()) == len(datos.strip().splitlines()) - 1
    assert "distrito" not in conteos  # la cabecera no se cuenta


# ---------------------------------------------------------------- Lab 04
import plan_direccionamiento as plan


def test_lab04_vnet_del_repositorio_sin_errores():
    espacio, subredes = plan.subredes_bicep_repositorio()
    assert espacio == "10.0.0.0/16"
    assert {"snet-app", "snet-db"} <= subredes.keys()
    assert plan.validar_vnet(espacio, subredes) == []


def test_lab04_calculos():
    assert plan.hosts_utilizables("10.0.2.0/24") == 251
    assert plan.hosts_utilizables("10.0.0.0/29") == 3
    assert plan.solapamientos({"a": "10.0.0.0/16", "b": "10.0.5.0/24", "c": "10.1.0.0/16"}) == [("a", "b")]
    assert len(plan.dividir("10.100.0.0/16", 24)) == 256


# ---------------------------------------------------------------- Lab 06
from reconciliador import Cluster, Especificacion, diferencia, reconciliar


def test_lab06_reconcilia_fallo_y_actualizacion():
    deseado = [Especificacion("kiosco", "v1", 3)]
    cluster = Cluster()
    reconciliar(deseado, cluster)
    assert cluster.replicas == {"kiosco": ["v1"] * 3}
    cluster.fallar("kiosco")
    assert diferencia(deseado, cluster) == [("crear", "kiosco", "v1")]
    reconciliar(deseado, cluster)
    reconciliar([Especificacion("kiosco", "v2", 2)], cluster)
    assert cluster.replicas == {"kiosco": ["v2", "v2"]}
    assert diferencia([Especificacion("kiosco", "v2", 2)], cluster) == []  # idempotente


def test_lab06_actualizacion_sin_quedarse_en_cero():
    cluster = Cluster()
    reconciliar([Especificacion("kiosco", "v1", 2)], cluster)
    for accion, _, _ in diferencia([Especificacion("kiosco", "v2", 2)], cluster)[:2]:
        assert accion == "crear"


# ---------------------------------------------------------------- Lab 07
from tsdb_mini import TSDB


def test_lab07_tsdb_rango_downsample_rate_y_retencion():
    db = TSDB(retencion_segundos=100)
    for t in range(0, 60, 10):
        db.insertar("tickets_total", t * 2, t, {"habilidad": "cocina"})
    db.insertar("tickets_total", 5, 60, {"habilidad": "cocina"})  # reinicio del contador
    assert db.rango("tickets_total", 10, 30, {"habilidad": "cocina"}) == [(10, 20), (20, 40), (30, 60)]
    assert db.downsample("tickets_total", 0, 59, 30, "max", {"habilidad": "cocina"}) == [(0, 40), (30, 100)]
    assert db.rate("tickets_total", 0, 60, {"habilidad": "cocina"}) == pytest.approx((100 + 5) / 60)
    db.insertar("tickets_total", 10, 200, {"habilidad": "cocina"})
    assert db.rango("tickets_total", 0, 1000, {"habilidad": "cocina"}) == [(200, 10)]
    with pytest.raises(ValueError):
        db.insertar("tickets_total", 1, 150, {"habilidad": "cocina"})


def test_lab07_exportador_publica_metricas():
    from prometheus_client import generate_latest

    import exporter
    exporter.generar_ticket("cocina")
    texto = generate_latest().decode()
    assert 'chambaya_tickets_total{habilidad="cocina"}' in texto
    assert "chambaya_ticket_latencia_segundos_bucket" in texto


def test_lab07_configuracion_prometheus_y_grafana(raiz):
    import json
    carpeta = raiz / "labs/lab07_monitoreo"
    prom = yaml.safe_load((carpeta / "prometheus.yml").read_text(encoding="utf-8"))
    assert prom["scrape_configs"][0]["static_configs"][0]["targets"] == ["exporter:8000"]
    reglas = yaml.safe_load((carpeta / "alertas.yml").read_text(encoding="utf-8"))
    assert len(reglas["groups"][0]["rules"]) == 2
    tablero = json.loads((carpeta / "grafana/dashboards/chambaya.json").read_text(encoding="utf-8"))
    assert len(tablero["panels"]) == 5


# ---------------------------------------------------------------- Lab 08
import autoscaler
import prueba_carga


def test_lab08_formula_hpa():
    assert autoscaler.replicas_deseadas(3, 90, 60) == 5
    assert autoscaler.replicas_deseadas(4, 63, 60) == 4  # dentro de la tolerancia
    assert autoscaler.replicas_deseadas(10, 10, 60, minimo=2) == 2
    assert autoscaler.replicas_deseadas(5, 300, 50, maximo=8) == 8


def test_lab08_amdahl_gustafson():
    assert autoscaler.speedup_amdahl(0.9, 1) == pytest.approx(1)
    assert autoscaler.speedup_amdahl(0.9, 10**6) == pytest.approx(10, rel=1e-3)
    assert autoscaler.speedup_gustafson(0.9, 8) == pytest.approx(7.3)


def test_lab08_elasticidad_mas_barata_que_capacidad_pico():
    carga = autoscaler.curva_diaria()
    fija = autoscaler.simular(carga, 15, "fija", replicas_fijas=6)
    elastica = autoscaler.simular(carga, 15, "elastica", minimo=2, utilizacion_objetivo=0.6, retardo_pasos=0)
    assert fija.solicitudes_perdidas == 0 and elastica.solicitudes_perdidas == 0
    assert elastica.costo < fija.costo


def test_lab08_percentil():
    assert prueba_carga.percentil([1, 2, 3, 4, 5], 50) == 3
    assert prueba_carga.percentil([], 95) == 0.0


# ---------------------------------------------------------------- Lab 09
import planificador as pl


def test_lab09_fcfs_sjf_rr():
    tareas = [pl.Tarea("a", 0, 8), pl.Tarea("b", 0, 2), pl.Tarea("c", 1, 4)]
    assert pl.fcfs(tareas).fin == {"a": 8, "b": 10, "c": 14}
    assert pl.sjf(tareas).fin == {"b": 2, "c": 6, "a": 14}
    rr = pl.round_robin(tareas, 3)
    assert rr.fin == {"b": 5, "c": 12, "a": 14}
    assert sum(fin - ini for _, ini, fin in rr.linea_tiempo) == 14
    assert pl.sjf(tareas).espera_promedio < pl.fcfs(tareas).espera_promedio


def test_lab09_bin_packing_ffd_no_peor_que_ff():
    solicitudes = [pl.Solicitud(f"r{i}", c, m) for i, (c, m) in enumerate(
        [(1, 10), (0.5, 6), (2.5, 4), (2.5, 2), (2, 1), (2.5, 4), (1, 4), (2, 1)])]
    ff, ffd, wf = pl.first_fit(solicitudes), pl.first_fit_decreasing(solicitudes), pl.worst_fit(solicitudes)
    assert ffd.hosts_usados < ff.hosts_usados < wf.hosts_usados
    for resultado in (ff, ffd, wf, pl.best_fit(solicitudes)):
        assert not resultado.rechazadas
        assert all(h.cpu_libre >= -1e-9 and h.memoria_libre >= -1e-9 for h in resultado.hosts)


def test_lab09_rechaza_lo_que_no_cabe():
    r = pl.first_fit([pl.Solicitud("enorme", 8, 1)], capacidad=(4, 16), max_hosts=2)
    assert [s.nombre for s in r.rechazadas] == ["enorme"]


def test_lab09_min_min_max_min():
    trabajos = {"t1": 400, "t2": 100, "t3": 300, "t4": 2000, "t5": 150}
    vms = {"vm-small": 100, "vm-large": 400}
    _, makespan_min = pl.min_min(trabajos, vms)
    asignacion, makespan_max = pl.max_min(trabajos, vms)
    assert set(asignacion) == set(trabajos)
    assert makespan_max < makespan_min  # una tarea larga favorece Max-Min
    assert makespan_max >= 2000 / 400


# ---------------------------------------------------------------- Labs 04 y 05 (IaC)
import shutil


def test_lab05_cloud_init_valido(raiz):
    texto = (raiz / "labs/lab05_vm/cloud-init.yaml").read_text(encoding="utf-8")
    assert texto.startswith("#cloud-config")
    datos = yaml.safe_load(texto)
    assert "docker.io" in datos["packages"]
    assert any("__IMAGE__" in comando for comando in datos["runcmd"])


@pytest.mark.skipif(not shutil.which("az"), reason="Azure CLI no instalada")
@pytest.mark.parametrize("plantilla", ["bicep/main.bicep", "labs/lab04_redes/hub_spoke.bicep",
                                       "labs/lab05_vm/vm.bicep"])
def test_lab04_lab05_bicep_compila(raiz, tmp_path, plantilla):
    salida = tmp_path / "plantilla.json"
    resultado = subprocess.run(f'az bicep build --file "{raiz / plantilla}" --outfile "{salida}"',
                               shell=True, capture_output=True)
    assert resultado.returncode == 0, resultado.stderr.decode(errors="replace")
    import json
    arm = json.loads(salida.read_text(encoding="utf-8"))
    assert arm["resources"]
