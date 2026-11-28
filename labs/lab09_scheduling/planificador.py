"""Laboratorio 09: algoritmos de planificación (scheduling) de recursos en la nube.

Incluye tres familias de algoritmos:

1. Planificación de tareas en una CPU/nodo: FCFS, SJF y Round Robin.
2. Colocación de máquinas virtuales o pods en hosts (bin packing):
   First Fit, Best Fit, Worst Fit y First Fit Decreasing.
3. Planificación de tareas independientes en VMs heterogéneas:
   Min-Min y Max-Min.

Ejecutar: python planificador.py
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field


# ---------------------------------------------------------------------------
# 1. Planificación de tareas en un nodo
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Tarea:
    nombre: str
    llegada: int
    duracion: int


@dataclass
class ResultadoTareas:
    algoritmo: str
    fin: dict[str, int]
    espera: dict[str, int]
    retorno: dict[str, int]
    linea_tiempo: list[tuple[str, int, int]] = field(default_factory=list)

    @property
    def espera_promedio(self) -> float:
        return sum(self.espera.values()) / len(self.espera)

    @property
    def retorno_promedio(self) -> float:
        return sum(self.retorno.values()) / len(self.retorno)


def _resultado(algoritmo: str, tareas: list[Tarea], fin: dict[str, int],
               linea: list[tuple[str, int, int]]) -> ResultadoTareas:
    retorno = {t.nombre: fin[t.nombre] - t.llegada for t in tareas}
    espera = {t.nombre: retorno[t.nombre] - t.duracion for t in tareas}
    return ResultadoTareas(algoritmo, fin, espera, retorno, linea)


def fcfs(tareas: list[Tarea]) -> ResultadoTareas:
    """First Come, First Served: no expropiativo, por orden de llegada."""
    reloj, fin, linea = 0, {}, []
    for tarea in sorted(tareas, key=lambda t: (t.llegada, t.nombre)):
        inicio = max(reloj, tarea.llegada)
        reloj = inicio + tarea.duracion
        fin[tarea.nombre] = reloj
        linea.append((tarea.nombre, inicio, reloj))
    return _resultado("FCFS", tareas, fin, linea)


def sjf(tareas: list[Tarea]) -> ResultadoTareas:
    """Shortest Job First no expropiativo: elige la tarea lista más corta."""
    pendientes = sorted(tareas, key=lambda t: (t.llegada, t.nombre))
    reloj, fin, linea = 0, {}, []
    while pendientes:
        listas = [t for t in pendientes if t.llegada <= reloj]
        if not listas:
            reloj = pendientes[0].llegada
            continue
        tarea = min(listas, key=lambda t: (t.duracion, t.llegada, t.nombre))
        pendientes.remove(tarea)
        inicio = reloj
        reloj += tarea.duracion
        fin[tarea.nombre] = reloj
        linea.append((tarea.nombre, inicio, reloj))
    return _resultado("SJF", tareas, fin, linea)


def round_robin(tareas: list[Tarea], quantum: int) -> ResultadoTareas:
    """Round Robin expropiativo con quantum fijo."""
    if quantum <= 0:
        raise ValueError("El quantum debe ser positivo.")
    por_llegar = deque(sorted(tareas, key=lambda t: (t.llegada, t.nombre)))
    restante = {t.nombre: t.duracion for t in tareas}
    cola: deque[Tarea] = deque()
    reloj, fin, linea = 0, {}, []

    def admitir_hasta(instante: int) -> None:
        while por_llegar and por_llegar[0].llegada <= instante:
            cola.append(por_llegar.popleft())

    admitir_hasta(reloj)
    while cola or por_llegar:
        if not cola:
            reloj = por_llegar[0].llegada
            admitir_hasta(reloj)
        tarea = cola.popleft()
        porcion = min(quantum, restante[tarea.nombre])
        linea.append((tarea.nombre, reloj, reloj + porcion))
        reloj += porcion
        restante[tarea.nombre] -= porcion
        admitir_hasta(reloj)
        if restante[tarea.nombre] > 0:
            cola.append(tarea)
        else:
            fin[tarea.nombre] = reloj
    return _resultado(f"RR(q={quantum})", tareas, fin, linea)


# ---------------------------------------------------------------------------
# 2. Colocación de VMs/pods en hosts (bin packing bidimensional CPU/RAM)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Solicitud:
    nombre: str
    cpu: float
    memoria: float


@dataclass
class Host:
    nombre: str
    cpu: float
    memoria: float
    asignadas: list[Solicitud] = field(default_factory=list)

    @property
    def cpu_libre(self) -> float:
        return self.cpu - sum(s.cpu for s in self.asignadas)

    @property
    def memoria_libre(self) -> float:
        return self.memoria - sum(s.memoria for s in self.asignadas)

    def cabe(self, s: Solicitud) -> bool:
        return s.cpu <= self.cpu_libre + 1e-9 and s.memoria <= self.memoria_libre + 1e-9

    def holgura_tras(self, s: Solicitud) -> float:
        """Holgura normalizada que quedaría tras colocar la solicitud."""
        return (self.cpu_libre - s.cpu) / self.cpu + (self.memoria_libre - s.memoria) / self.memoria


@dataclass
class Colocacion:
    algoritmo: str
    hosts: list[Host]
    rechazadas: list[Solicitud]

    @property
    def hosts_usados(self) -> int:
        return sum(1 for h in self.hosts if h.asignadas)

    def utilizacion_cpu(self) -> float:
        usados = [h for h in self.hosts if h.asignadas]
        if not usados:
            return 0.0
        return sum(h.cpu - h.cpu_libre for h in usados) / sum(h.cpu for h in usados)


def _colocar(algoritmo: str, solicitudes: list[Solicitud], capacidad: tuple[float, float],
             max_hosts: int, elegir) -> Colocacion:
    hosts = [Host(f"host-{i + 1}", *capacidad) for i in range(max_hosts)]
    rechazadas = []
    for solicitud in solicitudes:
        candidatos = [h for h in hosts if h.cabe(solicitud)]
        destino = elegir(candidatos, solicitud) if candidatos else None
        if destino is None:
            rechazadas.append(solicitud)
        else:
            destino.asignadas.append(solicitud)
    return Colocacion(algoritmo, hosts, rechazadas)


def _primero_activo(candidatos: list[Host], _s: Solicitud) -> Host:
    activos = [h for h in candidatos if h.asignadas]
    return activos[0] if activos else candidatos[0]


def first_fit(solicitudes, capacidad=(4.0, 16.0), max_hosts=10) -> Colocacion:
    return _colocar("First Fit", solicitudes, capacidad, max_hosts, lambda c, s: c[0])


def best_fit(solicitudes, capacidad=(4.0, 16.0), max_hosts=10) -> Colocacion:
    def elegir(candidatos, s):
        activos = [h for h in candidatos if h.asignadas]
        return min(activos, key=lambda h: h.holgura_tras(s)) if activos else candidatos[0]
    return _colocar("Best Fit", solicitudes, capacidad, max_hosts, elegir)


def worst_fit(solicitudes, capacidad=(4.0, 16.0), max_hosts=10) -> Colocacion:
    def elegir(candidatos, s):
        activos = [h for h in candidatos if h.asignadas]
        return max(activos, key=lambda h: h.holgura_tras(s)) if activos else candidatos[0]
    return _colocar("Worst Fit", solicitudes, capacidad, max_hosts, elegir)


def first_fit_decreasing(solicitudes, capacidad=(4.0, 16.0), max_hosts=10) -> Colocacion:
    ordenadas = sorted(
        solicitudes,
        key=lambda s: s.cpu / capacidad[0] + s.memoria / capacidad[1],
        reverse=True,
    )
    resultado = first_fit(ordenadas, capacidad, max_hosts)
    resultado.algoritmo = "First Fit Decreasing"
    return resultado


# ---------------------------------------------------------------------------
# 3. Min-Min y Max-Min sobre VMs heterogéneas
# ---------------------------------------------------------------------------
def _heuristica_min_max(trabajos: dict[str, float], velocidades: dict[str, float],
                        usar_max: bool) -> tuple[dict[str, str], float]:
    """trabajos: millones de instrucciones; velocidades: MIPS de cada VM."""
    disponible = {vm: 0.0 for vm in velocidades}
    asignacion: dict[str, str] = {}
    pendientes = dict(trabajos)
    while pendientes:
        mejores = {}
        for tarea, mi in pendientes.items():
            vm = min(velocidades, key=lambda v: (disponible[v] + mi / velocidades[v], v))
            mejores[tarea] = (disponible[vm] + mi / velocidades[vm], vm)
        selector = max if usar_max else min
        tarea = selector(mejores, key=lambda t: (mejores[t][0], t))
        completado, vm = mejores[tarea]
        disponible[vm] = completado
        asignacion[tarea] = vm
        del pendientes[tarea]
    return asignacion, max(disponible.values())


def min_min(trabajos, velocidades):
    return _heuristica_min_max(trabajos, velocidades, usar_max=False)


def max_min(trabajos, velocidades):
    return _heuristica_min_max(trabajos, velocidades, usar_max=True)


def main() -> None:
    tareas = [Tarea("ocr", 0, 8), Tarea("ticket", 0, 2), Tarea("reporte", 1, 4), Tarea("backup", 2, 6)]
    print("== Planificación de tareas en un nodo ==")
    for resultado in (fcfs(tareas), sjf(tareas), round_robin(tareas, 3)):
        print(f"{resultado.algoritmo:10} espera={resultado.espera_promedio:5.2f} "
              f"retorno={resultado.retorno_promedio:5.2f} linea={resultado.linea_tiempo}")

    print("\n== Colocación de réplicas en hosts de 4 vCPU / 16 GiB ==")
    solicitudes = [
        Solicitud("ocr-worker", 1.0, 10.0), Solicitud("kiosco-1", 0.5, 6.0),
        Solicitud("spark-exec-1", 2.5, 4.0), Solicitud("spark-exec-2", 2.5, 2.0),
        Solicitud("grafana", 2.0, 1.0), Solicitud("spark-exec-3", 2.5, 4.0),
        Solicitud("prometheus", 1.0, 4.0), Solicitud("kiosco-2", 2.0, 1.0),
    ]
    for algoritmo in (first_fit, best_fit, worst_fit, first_fit_decreasing):
        r = algoritmo(solicitudes)
        print(f"{r.algoritmo:22} hosts={r.hosts_usados} utilizacion_cpu={r.utilizacion_cpu():.0%} "
              f"rechazadas={[s.nombre for s in r.rechazadas]}")

    print("\n== Min-Min vs Max-Min (MI / MIPS) ==")
    trabajos = {"t1": 400, "t2": 100, "t3": 300, "t4": 2000, "t5": 150}
    vms = {"vm-small": 100, "vm-large": 400}
    for nombre, funcion in (("Min-Min", min_min), ("Max-Min", max_min)):
        asignacion, makespan = funcion(trabajos, vms)
        print(f"{nombre}: makespan={makespan:.2f}s asignacion={asignacion}")


if __name__ == "__main__":
    main()
