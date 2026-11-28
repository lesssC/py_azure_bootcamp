# Guía de laboratorio 03 — Programación distribuida: DFS, MapReduce, Hadoop y Spark

| Campo | Detalle |
|---|---|
| Unidad | Modelos de programación en la nube (temas 1 y 2) |
| Duración | 3 horas académicas |
| Modalidad | Parejas |
| Herramientas | Python 3.11+, Docker; opcional: imagen `apache/hadoop:3`, Azure HDInsight o Azure Databricks |
| Archivos | [generar_datos.py](generar_datos.py), [mapreduce.py](mapreduce.py), [hadoop/](hadoop/), [spark_job.py](spark_job.py), [Dockerfile.spark](Dockerfile.spark) |

## 1. Objetivos

1. Explicar cómo un sistema de archivos distribuido (HDFS, Azure Data Lake Storage Gen2) divide archivos en bloques replicados y por qué el cómputo se mueve hacia los datos.
2. Implementar y razonar las fases de MapReduce: *split*, *map*, *combine*, *partition/shuffle*, *sort* y *reduce*.
3. Ejecutar los mismos análisis con Hadoop Streaming y con Apache Spark (RDD, DataFrame y SQL) y comparar sus modelos de ejecución.

## 2. Fundamento breve

```text
 HDFS / ADLS            MAP (paralelo)             SHUFFLE                REDUCE (paralelo)
 bloque 1 ──► mapper 1 ─(distrito,1)─┐   hash(clave) % R   ┌─► reducer 1 ─► Ate 21, Comas 20...
 bloque 2 ──► mapper 2 ─(distrito,1)─┼────────────────────┤
 bloque 3 ──► mapper 3 ─(distrito,1)─┘   ordenar por clave └─► reducer 2 ─► Ventanilla 28...
```

- **HDFS**: un NameNode guarda metadatos; los DataNodes guardan bloques de 128 MB replicados (factor 3 por defecto). La localidad de datos reduce tráfico de red.
- **MapReduce (Hadoop)**: cada etapa escribe a disco; es tolerante a fallos y adecuado para lotes muy grandes.
- **Spark**: construye un DAG de transformaciones perezosas y mantiene datos en memoria; las etapas se separan por *shuffles*. Es varias veces más rápido en trabajos iterativos.
- **Otros**: Apache Flink y Kafka Streams (flujos), Dask y Ray (Python distribuido), Azure Synapse/Databricks/HDInsight y Amazon EMR como servicios administrados.

## 3. Procedimiento

### Parte A — Datos

```powershell
cd labs\lab03_mapreduce
python generar_datos.py                                   # 200 filas: datos\ofertas_muestra.csv
python generar_datos.py --filas 300000 --salida datos\ofertas_grande.csv
```

### Parte B — Motor MapReduce propio

```powershell
python mapreduce.py datos\ofertas_muestra.csv --trabajo ofertas_por_distrito
python mapreduce.py datos\ofertas_muestra.csv --trabajo conteo_palabras
python mapreduce.py datos\ofertas_muestra.csv --trabajo pago_promedio_por_habilidad
```

Mida la escalabilidad con el archivo grande y complete la tabla:

```powershell
foreach ($m in 1,2,4,8) { python mapreduce.py datos\ofertas_grande.csv --trabajo conteo_palabras --mappers $m --reducers 2 | Select-Object -Last 1 }
python mapreduce.py datos\ofertas_grande.csv --trabajo conteo_palabras --secuencial | Select-Object -Last 1
```

| Mappers | Tiempo (s) | Aceleración vs. 1 |
|---|---|---|
| 1 | | 1,00 |
| 2 | | |
| 4 | | |
| 8 | | |

Lea `_tarea_map` y responda: ¿por qué el promedio necesita un *combiner* que emita `(suma, cuenta)` y no puede promediar promedios?

### Parte C — Hadoop Streaming

La tubería local reproduce exactamente lo que Hadoop hace entre nodos (`sort` = *shuffle & sort*):

```powershell
Get-Content datos\ofertas_muestra.csv | python hadoop\mapper.py | Sort-Object | python hadoop\reducer.py
```

Con Hadoop real en un contenedor (modo *local*, un solo proceso JVM; la imagen pesa unos 2,6 GB):

```powershell
docker run --rm -v "${PWD}:/lab" -w /lab apache/hadoop:3 bash -c `
 "hadoop jar /opt/hadoop/share/hadoop/tools/lib/hadoop-streaming-*.jar -input datos/ofertas_muestra.csv -output /tmp/salida -mapper 'python hadoop/mapper.py' -reducer 'python hadoop/reducer.py' && cat /tmp/salida/part-*"
```

La imagen oficial se basa en CentOS 7 y solo incluye Python 2.7. Por eso `mapper.py` y `reducer.py` están escritos para funcionar con Python 2.7 y con Python 3.
Localice en el registro del trabajo los contadores `Map input records` y `Reduce output records` y explique sus valores.
Discuta qué implica que cada nodo del clúster necesite el intérprete y las bibliotecas del *mapper*: es la motivación para empaquetar los trabajos en contenedores.

### Parte D — Apache Spark

Spark se ejecuta en un contenedor Linux para evitar dependencias de Windows (`winutils`, rutas con espacios):

```powershell
cd ..\..
docker build -f labs\lab03_mapreduce\Dockerfile.spark -t lab03-spark labs\lab03_mapreduce
docker run --rm lab03-spark
docker run --rm -v "${PWD}\labs\lab03_mapreduce\datos:/lab/datos" lab03-spark python spark_job.py datos/ofertas_grande.csv
```

Analice el plan físico que imprime `explain()`: identifique `HashAggregate` parcial, `Exchange hashpartitioning` (*shuffle*) y `HashAggregate` final. Relacione cada uno con *combine*, *shuffle* y *reduce* de la Parte B.

### Parte E — En la nube (opcional, con créditos de estudiante)

Cargue `ofertas_grande.csv` a una cuenta de Azure Storage con espacio de nombres jerárquico (ADLS Gen2) y ejecute `spark_job.py` en Azure Databricks o Synapse Spark usando la ruta `abfss://<contenedor>@<cuenta>.dfs.core.windows.net/ofertas_grande.csv`.

## 4. Verificación automática

```powershell
python -m pytest -k lab03 -v                 # motor propio y streaming
python -m pytest -m docker -k lab03 -v       # Spark en contenedor
```

## 5. Entregables

1. Tabla de escalabilidad y gráfico de aceleración; explique por qué no es lineal (laboratorio 08, ley de Amdahl).
2. Resultados idénticos de los tres enfoques (motor propio, streaming y Spark) para `ofertas_por_distrito`.
3. Plan físico de Spark anotado.
4. Comparación Hadoop MapReduce vs. Spark: modelo de ejecución, uso de disco/memoria, tolerancia a fallos (re-ejecución de tareas vs. linaje de RDD) y casos de uso.

## 6. Rúbrica

| Criterio | Peso |
|---|---|
| Motor MapReduce ejecutado y medido | 25 % |
| Hadoop Streaming funcional | 20 % |
| Spark funcional con plan analizado | 25 % |
| Análisis comparativo y respuestas | 30 % |
