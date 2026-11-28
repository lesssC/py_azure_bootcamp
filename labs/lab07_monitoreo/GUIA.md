# Guía de laboratorio 07 — Monitoreo, series temporales, visualización y métricas

| Campo | Detalle |
|---|---|
| Unidad | Monitoreo en Nube (temas 1 a 4) |
| Duración | 3 horas académicas |
| Modalidad | Parejas |
| Herramientas | Docker Compose, Prometheus 2.55, Grafana 11, Python 3.11+, Azure Monitor/Log Analytics (opcional) |
| Archivos | [exporter.py](exporter.py), [tsdb_mini.py](tsdb_mini.py), [docker-compose.yml](docker-compose.yml), [prometheus.yml](prometheus.yml), [alertas.yml](alertas.yml), [grafana/](grafana/), [consultas.kql](consultas.kql) |

## 1. Objetivos

1. Clasificar sistemas de monitoreo: métricas, logs, trazas (los tres pilares de la observabilidad); *pull* vs. *push*; caja blanca vs. caja negra; autoalojado vs. administrado.
2. Comprender el modelo de datos de una base de datos de series temporales (TSDB): series identificadas por nombre y etiquetas, muestras `(timestamp, valor)`, compresión, retención y *downsampling*.
3. Instrumentar chambaYA, recolectar con Prometheus, visualizar en Grafana y definir alertas.
4. Diferenciar tipos de métricas (*counter*, *gauge*, *histogram*, *summary*) y los métodos USE, RED y las cuatro señales doradas.

## 2. Fundamento breve

```text
 exporter.py ──/metrics (pull cada 5 s)──► Prometheus (TSDB + reglas) ──PromQL──► Grafana
 (chambaYA)                                      │
                                                 └── alertas.yml (LatenciaTicketAlta, ExportadorCaido)
 Azure:  Container Apps ──logs/métricas──► Log Analytics (KQL) ──► Workbooks / Alertas de Azure Monitor
```

| Tipo de métrica | Comportamiento | Ejemplo en `exporter.py` | Consulta típica |
|---|---|---|---|
| Counter | Solo crece (se reinicia a 0) | `chambaya_tickets_total` | `rate(x[1m])` |
| Gauge | Sube y baja | `chambaya_usuarios_activos` | valor directo, `avg_over_time` |
| Histogram | Cubetas acumuladas | `chambaya_ticket_latencia_segundos` | `histogram_quantile(0.95, ...)` |
| Summary | Cuantiles en el cliente | — | no agregable entre instancias |

- **USE** (recursos): utilización, saturación, errores.
- **RED** (servicios): tasa (*rate*), errores, duración.
- **Señales doradas (Google SRE):** latencia, tráfico, errores, saturación.

## 3. Procedimiento

### Parte A — TSDB mínima

Lea [tsdb_mini.py](tsdb_mini.py) y ejecute en Python:

```powershell
cd labs\lab07_monitoreo
python -c "from tsdb_mini import TSDB; db=TSDB(3600); [db.insertar('cpu', v, t, {'pod':'a'}) for t,v in enumerate([10,20,90,85,30,15])]; print(db.downsample('cpu',0,5,2,'max',{'pod':'a'}))"
cd ..\..
```

Explique por qué una TSDB exige inserción en orden temporal (*append-only*) y cómo eso permite comprimir (delta-of-delta, Gorilla/XOR).

### Parte B — Pila de monitoreo

```powershell
docker compose -f labs\lab07_monitoreo\docker-compose.yml up -d --build
```

| Servicio | URL |
|---|---|
| Métricas crudas | http://localhost:8000/metrics |
| Prometheus | http://localhost:9090 |
| Grafana (tablero provisionado *chambaYA - Laboratorio 07*) | http://localhost:3000 |

En Prometheus (*Graph*) ejecute y capture:

```text
up
sum by (habilidad) (rate(chambaya_tickets_total[1m]))
histogram_quantile(0.95, sum(rate(chambaya_ticket_latencia_segundos_bucket[1m])) by (le))
avg_over_time(chambaya_usuarios_activos[5m])
prometheus_tsdb_head_series
```

Revise *Status → Rules* y *Alerts*. Provoque la alerta `ExportadorCaido`:

```powershell
docker compose -f labs\lab07_monitoreo\docker-compose.yml stop exporter
# espere ~45 s y observe Alerts; luego:
docker compose -f labs\lab07_monitoreo\docker-compose.yml start exporter
```

En Grafana, añada un panel nuevo con la tasa de errores HTTP o con `process_resident_memory_bytes` y exporte el JSON del tablero.

### Parte C — Monitoreo administrado en Azure (opcional)

El Bicep del proyecto envía los logs de Container Apps a Log Analytics. En *Azure Portal → Log Analytics → Logs* ejecute las consultas de [consultas.kql](consultas.kql) y fije una en un *Workbook*. Cree una alerta de métrica:

```powershell
$id = az containerapp show -g rg-redsosten-student -n ca-redsosten-kiosco --query id -o tsv
az monitor metrics list --resource $id --metric Requests Replicas --interval PT5M -o table
```

### Limpieza

```powershell
docker compose -f labs\lab07_monitoreo\docker-compose.yml down
```

## 4. Verificación automática

```powershell
python -m pytest -k lab07 -v
python -m pytest -m docker -k lab07 -v
```

## 5. Entregables

1. Capturas de las cinco consultas PromQL y del tablero de Grafana.
2. Evidencia de la alerta en estado *Firing* y su resolución.
3. Tabla que clasifique cada métrica de `exporter.py` según USE/RED/señales doradas.
4. Respuestas:
   - Compare Prometheus (*pull*) con Azure Monitor / InfluxDB (*push*). ¿Cuál conviene si las réplicas escalan a cero?
   - ¿Por qué no se debe usar una etiqueta con el identificador del usuario? (cardinalidad).
   - ¿Qué ventaja tiene un *histogram* sobre un *summary* cuando hay varias réplicas?

## 6. Rúbrica

| Criterio | Peso |
|---|---|
| TSDB mínima comprendida | 15 % |
| Pila Prometheus + Grafana funcional con consultas | 35 % |
| Alertas evidenciadas | 20 % |
| Clasificación de métricas y respuestas | 30 % |
