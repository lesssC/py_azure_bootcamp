# Guía de laboratorio 01 — Fundamentos y componentes del contenedor

| Campo | Detalle |
|---|---|
| Unidad | Plataformas basadas en Contenedores (temas 1 y 2) |
| Duración | 2 horas académicas |
| Modalidad | Individual |
| Herramientas | Docker Desktop 4.x (motor 28.x), Python 3.11+, PowerShell |
| Base | Aplicación chambaYA (`src/`) |

## 1. Objetivos

1. Diferenciar imagen, capa, contenedor y registro, y construir la imagen de chambaYA.
2. Comprobar que un contenedor es un proceso aislado por *namespaces* (PID, red, montaje, UTS).
3. Limitar y medir los cuatro componentes del contenedor —procesamiento, memoria, disco y red— mediante *cgroups v2*, volúmenes y redes de Docker.

## 2. Fundamento breve

Un contenedor no es una máquina virtual: es un proceso del kernel del anfitrión con una vista restringida del sistema.
Los *namespaces* aíslan lo que el proceso **ve**; los *cgroups* limitan lo que el proceso **consume**; el sistema de archivos por capas (*OverlayFS*) le entrega un disco propio de copia en escritura.

| Componente | Mecanismo del kernel | Opción de Docker | Archivo que lo evidencia |
|---|---|---|---|
| Procesamiento | cgroup `cpu` (CFS quota/period) | `--cpus`, `--cpu-shares`, `--cpuset-cpus` | `/sys/fs/cgroup/cpu.max` |
| Memoria | cgroup `memory` (OOM killer) | `--memory`, `--memory-swap` | `/sys/fs/cgroup/memory.max` |
| Disco | OverlayFS + volúmenes/bind mounts | `-v`, `--mount`, `--read-only`, `--tmpfs` | `/proc/self/mounts` |
| Red | namespace `net` + `veth` + bridge + NAT | `--network`, `-p` | `/proc/net/fib_trie` |
| Procesos | cgroup `pids` | `--pids-limit` | `/sys/fs/cgroup/pids.max` |

El script [inspeccion.py](inspeccion.py) lee esos archivos desde dentro del contenedor y los reporta en JSON.

## 3. Requisitos previos

```powershell
docker version
git clone https://github.com/lesssC/py_azure_bootcamp.git
cd py_azure_bootcamp
```

## 4. Procedimiento

### Parte A — Imagen y capas

1. Revise [src/Dockerfile](../../src/Dockerfile) e identifique la imagen base, las capas de dependencias y el comando de arranque.
2. Construya la imagen y observe sus capas:

```powershell
docker build -t chambaya:lab .\src
docker image history chambaya:lab
docker image inspect chambaya:lab --format "{{.Size}} bytes, {{len .RootFS.Layers}} capas"
```

3. Ejecute la aplicación (sin variables de Azure usa el catálogo demo) y abra `http://localhost:8501`:

```powershell
docker run -d --name kiosco -p 8501:8501 chambaya:lab
docker logs -f kiosco      # Ctrl+C para salir del seguimiento
```

### Parte B — Aislamiento con namespaces

```powershell
docker exec kiosco sh -c "tr '\0' ' ' < /proc/1/cmdline; echo; ls /proc | grep -E '^[0-9]+$'"
docker exec kiosco hostname
docker top kiosco
```

Compare el PID 1 dentro del contenedor con el PID que muestra `docker top` en el anfitrión.

### Parte C — Procesamiento, memoria y procesos

1. Inspeccione los límites con un contenedor restringido:

```powershell
docker run --rm --cpus 0.5 --memory 256m --pids-limit 64 `
  -v "${PWD}\labs\lab01_contenedores:/lab:ro" python:3.11-slim python /lab/inspeccion.py
```

2. Repita sin límites y compare `limite_cpu_vcpu`, `limite_memoria_bytes` y `limite_pids`.
3. Provoque un *OOM kill* y verifíquelo:

```powershell
docker run --name oom --memory 64m python:3.11-slim python -c "x = bytearray(200*1024*1024)"
docker inspect oom --format "OOMKilled={{.State.OOMKilled}} ExitCode={{.State.ExitCode}}"
docker rm oom
```

4. Mida el consumo en vivo del kiosco y actualice sus límites sin reiniciarlo:

```powershell
docker stats --no-stream kiosco
docker update --cpus 0.25 --memory 512m --memory-swap 512m kiosco
docker stats --no-stream kiosco
```

### Parte D — Disco: capas, volúmenes y sistema de archivos de solo lectura

```powershell
docker run --rm python:3.11-slim sh -c "echo hola > /tmp/a.txt && cat /tmp/a.txt"   # capa efímera
docker volume create datos-lab01
docker run --rm -v datos-lab01:/datos python:3.11-slim sh -c "date >> /datos/registro.txt"
docker run --rm -v datos-lab01:/datos python:3.11-slim cat /datos/registro.txt         # persiste
docker run --rm --read-only --tmpfs /tmp python:3.11-slim sh -c "touch /x || echo 'raíz de solo lectura'"
docker system df
```

### Parte E — Red

```powershell
docker network create --driver bridge red-lab01
docker run -d --name api --network red-lab01 nginx:1.27-alpine
docker run --rm --network red-lab01 curlimages/curl -s http://api | Select-String "Welcome"
docker run --rm --network none python:3.11-slim python -c "import socket; socket.create_connection(('8.8.8.8',53),2)"
docker network inspect red-lab01 --format "{{json .IPAM.Config}}"
```

El último `docker run` debe fallar: `--network none` deja solo la interfaz *loopback*.

### Limpieza

```powershell
docker rm -f kiosco api; docker network rm red-lab01; docker volume rm datos-lab01
```

## 5. Verificación automática

```powershell
python -m pytest -m docker -k lab01 -v
```

## 6. Entregables

1. Capturas de `docker image history`, del JSON de `inspeccion.py` con y sin límites, del OOM kill y de `docker stats` antes y después de `docker update`.
2. Tabla que relacione cada opción de Docker usada con el archivo del kernel que la evidencia.
3. Respuestas:
   - ¿Por qué `os.cpu_count()` sigue mostrando todos los núcleos aunque se use `--cpus 0.5`? ¿Qué implica para aplicaciones que dimensionan hilos con ese valor?
   - ¿Qué diferencia hay entre un volumen nombrado, un *bind mount* y un `tmpfs`? ¿Cuál usaría para la base de datos y cuál para secretos?
   - En Azure Container Apps, chambaYA usa `cpu: 0.25` y `memory: 0.5Gi` ([resources.bicep](../../bicep/modules/resources.bicep)). ¿Qué mecanismo aplica esos límites?

## 7. Rúbrica

| Criterio | Peso |
|---|---|
| Construcción y ejecución correcta de la imagen | 20 % |
| Evidencia de límites de CPU, memoria y PIDs | 30 % |
| Pruebas de persistencia de disco y aislamiento de red | 25 % |
| Calidad técnica de las respuestas | 25 % |
