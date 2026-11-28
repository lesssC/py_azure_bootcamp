# Guía de laboratorio 09 — Planificación (scheduling) de recursos en la nube

| Campo | Detalle |
|---|---|
| Unidad | Planificación (Scheduling) |
| Duración | 3 horas académicas |
| Modalidad | Individual |
| Herramientas | Python 3.11+, `kubectl` y clúster del laboratorio 02 (opcional) |
| Archivos | [planificador.py](planificador.py) |

## 1. Objetivos

1. Clasificar estrategias de planificación: por niveles (aplicación, VM, clúster), estática vs. dinámica, centralizada vs. distribuida, expropiativa vs. no expropiativa, en línea vs. por lotes.
2. Implementar y comparar algoritmos de tareas (FCFS, SJF, Round Robin), de colocación (First Fit, Best Fit, Worst Fit, First Fit Decreasing) y heurísticas para VMs heterogéneas (Min-Min, Max-Min).
3. Relacionar los algoritmos con el *kube-scheduler* (filtrado y puntuación), *requests/limits*, afinidad, *taints/tolerations* y prioridades.

## 2. Fundamento breve

| Objetivo de optimización | Métrica | Algoritmo que lo favorece |
|---|---|---|
| Tiempo de respuesta | Espera promedio | SJF / SRTF |
| Equidad / interactividad | Tiempo hasta la primera respuesta | Round Robin |
| Consolidación y ahorro energético | Hosts usados, utilización | Best Fit, First Fit Decreasing |
| Balanceo de carga | Desviación de utilización | Worst Fit, `LeastAllocated` en Kubernetes |
| Makespan en lotes | Fin de la última tarea | Max-Min (si hay tareas largas), Min-Min (muchas cortas) |

*Bin packing* es NP-difícil; FFD garantiza como máximo `11/9·OPT + 6/9` contenedores. El *kube-scheduler* filtra nodos factibles (recursos, *taints*, afinidad) y luego puntúa (`LeastAllocated`, `MostAllocated`, distribución por topología).

## 3. Procedimiento

### Parte A — Algoritmos

```powershell
python labs\lab09_scheduling\planificador.py
```

1. Dibuje el diagrama de Gantt de FCFS, SJF y RR(q=3) y verifique la espera promedio a mano.
2. Cambie el quantum a 1, 2, 4 y 8: grafique espera promedio vs. quantum y número de cambios de contexto.
3. Compare hosts usados y utilización de CPU entre FF, BF, WF y FFD. ¿Por qué ordenar de mayor a menor ayuda?
4. Explique por qué Max-Min obtiene menor *makespan* que Min-Min con la tarea `t4` (2000 MI).

### Parte B — Experimento con carga aleatoria

Agregue al final de `main()`:

```python
import random
random.seed(1)
algoritmos = (first_fit, best_fit, worst_fit, first_fit_decreasing)
resultados = {f.__name__: [] for f in algoritmos}
for _ in range(200):
    lote = [Solicitud(f"p{i}", random.choice([0.25, 0.5, 1, 2]), random.choice([0.5, 1, 2, 4, 8]))
            for i in range(30)]
    for f in algoritmos:
        resultados[f.__name__].append(f(lote, max_hosts=40).hosts_usados)
for nombre, hosts in resultados.items():
    print(f"{nombre:22} hosts promedio = {sum(hosts) / len(hosts):.2f}")
```

Reporte el promedio de hosts por algoritmo y relaciónelo con costo y consumo energético.
Con dos dimensiones (CPU y memoria), FFD no siempre supera a First Fit en promedio, aunque sí lo hizo en el ejemplo de la Parte A; la cota 11/9·OPT + 6/9 solo vale para una dimensión. Explique por qué ordenar por la suma de CPU y memoria normalizadas no garantiza un mejor empaquetado y proponga otro criterio de orden (por ejemplo, la dimensión dominante).

### Parte C — Scheduler de Kubernetes (opcional)

Con el clúster del laboratorio 02:

```powershell
kubectl describe node | Select-String -Pattern "Allocatable|cpu|memory" | Select-Object -First 12
kubectl -n chambaya delete hpa kiosco          # evita que el HPA devuelva el Deployment a 6 réplicas
kubectl -n chambaya scale deployment kiosco --replicas 40
kubectl -n chambaya get pods --field-selector=status.phase=Pending
kubectl -n chambaya describe pod (kubectl -n chambaya get pods --field-selector=status.phase=Pending -o name | Select-Object -First 1)
kubectl -n chambaya scale deployment kiosco --replicas 2
kubectl apply -f labs\lab02_multicontenedor_k8s\k8s\   # restaura el HPA
```

Con 40 réplicas que piden `250m` cada una, solo caben las que suman la CPU asignable del nodo; el resto queda en `Pending`.

El evento `FailedScheduling: Insufficient cpu` muestra el filtrado por `requests`. Pruebe también:

```powershell
kubectl taint nodes --all dedicado=analitica:NoSchedule
kubectl -n chambaya rollout restart deployment kiosco; kubectl -n chambaya get pods
kubectl taint nodes --all dedicado=analitica:NoSchedule-
```

## 4. Verificación automática

```powershell
python -m pytest -k lab09 -v
```

## 5. Entregables

1. Diagramas de Gantt y tabla de métricas de la Parte A.
2. Gráfico espera vs. quantum.
3. Resultados del experimento aleatorio.
4. Evidencias de `FailedScheduling` y del efecto del *taint* (si realizó la Parte C).
5. Respuestas:
   - ¿Qué algoritmo de la Parte A se parece a la estrategia `MostAllocated` y cuál a `LeastAllocated`?
   - ¿Por qué el *scheduler* usa `requests` y no `limits` para decidir?
   - Proponga una política para chambaYA que combine prioridad (kiosco interactivo) y lotes (Spark nocturno) en el mismo clúster.

## 6. Rúbrica

| Criterio | Peso |
|---|---|
| Implementación y análisis de algoritmos de tareas | 25 % |
| Bin packing y Min-Min/Max-Min | 30 % |
| Experimento y relación con Kubernetes | 20 % |
| Respuestas | 25 % |
