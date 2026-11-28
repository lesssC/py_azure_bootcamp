"""Laboratorio 03: los mismos trabajos con Apache Spark (RDD y DataFrame).

Uso local (requiere Java 17+ y `pip install pyspark`):
    python spark_job.py datos/ofertas_muestra.csv
En un clúster: spark-submit --master yarn spark_job.py hdfs:///datos/ofertas.csv
"""

from __future__ import annotations

import re
import sys

from pyspark.sql import SparkSession
from pyspark.sql import functions as F

PALABRAS_VACIAS = {"de", "la", "el", "en", "y", "a", "los", "las", "con", "18"}


def crear_sesion(nombre: str = "lab03-chambaya") -> SparkSession:
    return (SparkSession.builder.appName(nombre)
            .master("local[*]")
            .config("spark.sql.shuffle.partitions", "4")
            .config("spark.ui.showConsoleProgress", "false")
            .getOrCreate())


def conteo_palabras_rdd(spark: SparkSession, ruta: str) -> dict[str, int]:
    df = spark.read.option("header", True).csv(ruta)
    rdd = (df.select("requisitos").rdd
           .flatMap(lambda fila: re.findall(r"[a-záéíóúñü]+", fila[0].lower()))
           .filter(lambda palabra: palabra not in PALABRAS_VACIAS)
           .map(lambda palabra: (palabra, 1))
           .reduceByKey(lambda a, b: a + b))
    return dict(rdd.collect())


def ofertas_por_distrito_df(spark: SparkSession, ruta: str) -> dict[str, int]:
    df = spark.read.option("header", True).csv(ruta)
    filas = df.groupBy("distrito").count().collect()
    return {fila["distrito"]: fila["count"] for fila in filas}


def pago_promedio_por_habilidad_sql(spark: SparkSession, ruta: str) -> dict[str, float]:
    spark.read.option("header", True).option("inferSchema", True).csv(ruta) \
        .createOrReplaceTempView("ofertas")
    filas = spark.sql(
        "SELECT habilidad, ROUND(AVG(pago_diario), 2) AS promedio "
        "FROM ofertas GROUP BY habilidad ORDER BY promedio DESC"
    ).collect()
    return {fila["habilidad"]: float(fila["promedio"]) for fila in filas}


def main() -> None:
    ruta = sys.argv[1] if len(sys.argv) > 1 else "datos/ofertas_muestra.csv"
    spark = crear_sesion()
    spark.sparkContext.setLogLevel("ERROR")
    try:
        palabras = conteo_palabras_rdd(spark, ruta)
        print("Top palabras (RDD):", sorted(palabras.items(), key=lambda kv: -kv[1])[:5])
        print("Ofertas por distrito (DataFrame):", ofertas_por_distrito_df(spark, ruta))
        print("Pago promedio por habilidad (Spark SQL):", pago_promedio_por_habilidad_sql(spark, ruta))
        df = spark.read.option("header", True).csv(ruta)
        print("Plan físico de la agregación por distrito:")
        df.groupBy("distrito").agg(F.count("*")).explain()
    finally:
        spark.stop()


if __name__ == "__main__":
    main()
