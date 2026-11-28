# Guía de laboratorio 08 — Escalabilidad y elasticidad

| Campo | Detalle |
|---|---|
| Unidad | Escalabilidad y Elasticidad (temas 1, 2 y 3) |
| Duración | 3 horas académicas |
| Modalidad | Parejas |
| Herramientas | Python 3.11+, Docker Compose, `kubectl` (opcional), Azure CLI (opcional) |
| Archivos | [autoscaler.py](autoscaler.py), [prueba_carga.py](prueba_carga.py), [HPA en k8s/chambaya.yaml](../lab02_multicontenedor_k8s/k8s/chambaya.yaml) |

## 1. Objetivos

1. Distinguir **escalabilidad** (capacidad de crecer con más recursos manteniendo el rendimiento) de **elasticidad** (ajustar recursos automáticamente a la demanda, hacia arriba y hacia abajo).
2. Medir escalado **vertical** (más recursos por instancia) y **horizontal** (más instancias) sobre chambaYA.
3. Analizar los límites teóricos con las leyes de Amdahl y Gustafson.
4. Evaluar adaptabilidad, eficiencia y costo de políticas fijas, reactivas y predictivas.

## 2. Fundamento breve

- **HPA de Kubernetes:** `réplicas = ceil(réplicas_actuales × métrica_actual / métrica_objetivo)`, con tolerancia de 10 %, límites mínimo/máximo y ventana de estabilización.
- **Container Apps (KEDA):** reglas por HTTP concurrente, CPU, memoria o colas; permite escalar a cero (`minReplicas: 0`) a costa del arranque en frío.
- **Amdahl:** `S(N) = 1 / ((1 − p) + p/N)`; con `p = 0,9` la aceleración nunca supera 10.
- **Gustafson:** `S(N) = (1 − p) + p·N`; si el problema crece con N, la aceleración crece casi linealmente.

| Política | Ventaja | Riesgo |
|---|---|---|
| Capacidad fija para el pico | Sin pérdidas | Costo alto, recursos ociosos |
| Capacidad fija media | Barata | Pérdidas en horas punta |
| Reactiva (HPA/KEDA) | Ajusta costo a la demanda | Retardo de reacción |
| Predictiva / programada | Se adelanta a picos conocidos | Requiere historial y modelos |

## 3. Procedimiento

### Parte A — Modelos

```powershell
python labs\lab08_escalabilidad\autoscaler.py
```

1. Verifique a mano: 3 réplicas al 90 % de CPU con objetivo 60 % → ¿cuántas réplicas?
2. Grafique (Excel o matplotlib) Amdahl y Gustafson para `p ∈ {0,5; 0,9; 0,99}` y `N` de 1 a 64.
3. Compare los cuatro escenarios de la curva diaria: costo en réplica-hora y solicitudes perdidas. Explique por qué la política reactiva pierde solicitudes a las 7–9 h y la "sin retardo" no.
4. Cambie `retardo_pasos`, `utilizacion_objetivo` y `minimo` y encuentre la configuración de menor costo con cero pérdidas.

### Parte B — Escalado horizontal medido

```powershell
docker compose -f labs\lab02_multicontenedor_k8s\docker-compose.yml up -d --build --wait
foreach ($n in 1,2,4) {
  docker compose -f labs\lab02_multicontenedor_k8s\docker-compose.yml up -d --scale kiosco=$n --no-recreate --wait
  python labs\lab08_escalabilidad\prueba_carga.py --url http://localhost:8080/ --solicitudes 400 --concurrencia 40
}
```

### Parte C — Escalado vertical medido

```powershell
docker compose -f labs\lab02_multicontenedor_k8s\docker-compose.yml up -d --scale kiosco=1 --no-recreate --wait
$c = docker compose -f labs\lab02_multicontenedor_k8s\docker-compose.yml ps -q kiosco
foreach ($cpu in 0.25,0.5,1.0) {
  docker update --cpus $cpu $c | Out-Null
  python labs\lab08_escalabilidad\prueba_carga.py --url http://localhost:8080/ --solicitudes 400 --concurrencia 40
}
docker compose -f labs\lab02_multicontenedor_k8s\docker-compose.yml down
```

Registre en una tabla `rps`, `p50_ms`, `p95_ms` y errores para cada configuración.

### Parte D — Elasticidad real (opcional)

Kubernetes (con el clúster del laboratorio 02 y `metrics-server` instalado):

```powershell
kubectl -n chambaya get hpa kiosco -w
python labs\lab08_escalabilidad\prueba_carga.py --url http://localhost:30851/ --solicitudes 5000 --concurrencia 80
```

Azure Container Apps (regla HTTP; en producción el proyecto fija 1 réplica para evitar arranques en frío):

```powershell
az containerapp update -g rg-redsosten-student -n ca-redsosten-kiosco `
  --min-replicas 0 --max-replicas 3 --scale-rule-name http-concurrente --scale-rule-type http --scale-rule-http-concurrency 20
az containerapp replica list -g rg-redsosten-student -n ca-redsosten-kiosco -o table
```

Restaure después `--min-replicas 1 --max-replicas 1` para dejar el entorno como estaba.

## 4. Verificación automática

```powershell
python -m pytest -k lab08 -v
python -m pytest -m docker -k lab08 -v
```

## 5. Entregables

1. Gráficos de Amdahl/Gustafson y de la curva diaria con réplicas por hora.
2. Tablas de escalado horizontal y vertical con conclusiones sobre el punto de saturación.
3. Configuración óptima de la Parte A justificada.
4. Respuestas:
   - ¿Por qué Streamlit (sesiones con WebSocket) dificulta el escalado horizontal y qué haría (afinidad de sesión, estado externo)?
   - ¿Qué es el *thrashing* del autoescalado y cómo lo evitan la tolerancia y la ventana de estabilización?
   - Defina eficiencia `E = S(N)/N` y calcule la de sus mediciones.

## 6. Rúbrica

| Criterio | Peso |
|---|---|
| Modelos y análisis teórico | 25 % |
| Mediciones horizontales y verticales | 35 % |
| Optimización de política elástica | 15 % |
| Respuestas | 25 % |
