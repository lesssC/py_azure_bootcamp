# Guía de laboratorio 02 — Plataformas multi-contenedor y Kubernetes

| Campo | Detalle |
|---|---|
| Unidad | Plataformas basadas en Contenedores (temas 3 y 4) |
| Duración | 3 horas académicas |
| Modalidad | Parejas |
| Herramientas | Docker Desktop (Compose v2), `kubectl`; Kubernetes de Docker Desktop, kind, minikube o k3s |
| Archivos | [docker-compose.yml](docker-compose.yml), [nginx.conf](nginx.conf), [k8s/chambaya.yaml](k8s/chambaya.yaml) |

## 1. Objetivos

1. Componer una plataforma de varios contenedores con red frontal, red interna sin Internet, réplicas, límites y *healthchecks*.
2. Describir la arquitectura de Kubernetes: plano de control (API server, etcd, scheduler, controller manager) y nodos (kubelet, kube-proxy, runtime de contenedores).
3. Desplegar chambaYA con objetos declarativos: Namespace, ConfigMap, Secret, Deployment, Service, HPA y PodDisruptionBudget.

## 2. Fundamento breve

Docker Compose orquesta varios contenedores en **un solo anfitrión**. Kubernetes generaliza la idea a un **clúster**: el usuario declara un estado deseado en la API y los controladores lo reconcilian de forma continua (ver laboratorio 06).

```text
           Plano de control                           Nodo de trabajo (×N)
 ┌──────────────────────────────────────┐     ┌───────────────────────────────┐
 │ kube-apiserver ◄──► etcd             │     │ kubelet ──► containerd ──► Pods│
 │   ▲      ▲                           │◄───►│ kube-proxy (iptables/IPVS)     │
 │ scheduler  controller-manager        │     │ CNI (red de Pods)              │
 └──────────────────────────────────────┘     └───────────────────────────────┘
```

| Compose | Kubernetes | Para qué sirve |
|---|---|---|
| `service` + `deploy.replicas` | Deployment + ReplicaSet | Réplicas idénticas y actualización progresiva |
| DNS interno del proyecto | Service (ClusterIP/NodePort) + CoreDNS | Descubrimiento y balanceo |
| `environment`, archivos `.env` | ConfigMap y Secret | Configuración separada de la imagen |
| `healthcheck` | `startupProbe`, `readinessProbe`, `livenessProbe` | Salud y tráfico solo a réplicas listas |
| `deploy.resources.limits` | `resources.requests/limits` | Entrada del *scheduler* y aislamiento |
| — | HorizontalPodAutoscaler | Elasticidad (laboratorio 08) |

## 3. Procedimiento

### Parte A — Plataforma multi-contenedor con Compose

```powershell
docker compose -f labs\lab02_multicontenedor_k8s\docker-compose.yml up -d --build --wait
docker compose -f labs\lab02_multicontenedor_k8s\docker-compose.yml ps
1..30 | ForEach-Object { (Invoke-WebRequest http://localhost:8080/_stcore/health -UseBasicParsing).Headers["X-Upstream"] } | Group-Object | Select-Object Name, Count
```

La cabecera `X-Upstream` muestra que las peticiones se reparten entre las IP de las dos réplicas. Nginx resuelve el nombre `kiosco` con el DNS interno de Docker, que devuelve ambas direcciones; el reparto no es estrictamente alterno.
Abra `http://localhost:8080` y genere un ticket.

Compruebe el aislamiento de la red interna (`internal: true`):

```powershell
docker compose -f labs\lab02_multicontenedor_k8s\docker-compose.yml exec kiosco curl -m 5 https://mcr.microsoft.com
```

Debe fallar: las réplicas no tienen salida a Internet ni puertos publicados; solo el balanceador está en ambas redes.

Escale y observe la resiliencia:

```powershell
docker compose -f labs\lab02_multicontenedor_k8s\docker-compose.yml up -d --scale kiosco=3 --no-recreate
docker compose -f labs\lab02_multicontenedor_k8s\docker-compose.yml kill kiosco   # luego: up -d
docker compose -f labs\lab02_multicontenedor_k8s\docker-compose.yml down
```

### Parte B — Kubernetes

1. Habilite un clúster local. Opciones: *Settings → Kubernetes → Enable* en Docker Desktop, `kind create cluster` o `minikube start`.
   Sin habilitar nada, también puede usar k3s dentro de Docker:

```powershell
docker run -d --name k3s --privileged -p 6443:6443 -p 30851:30851 rancher/k3s:v1.31.4-k3s1 server --disable traefik
Start-Sleep 20; docker exec k3s cat /etc/rancher/k3s/k3s.yaml > $env:TEMP\k3s.yaml
$env:KUBECONFIG = "$env:TEMP\k3s.yaml"
docker compose -f labs\lab02_multicontenedor_k8s\docker-compose.yml build   # crea chambaya:lab
docker save chambaya:lab -o $env:TEMP\chambaya.tar                         # imagen local al nodo
docker cp $env:TEMP\chambaya.tar k3s:/tmp/chambaya.tar
docker exec k3s ctr images import /tmp/chambaya.tar
```

Se usa un archivo intermedio porque Windows PowerShell 5.1 altera los datos binarios que pasan por una tubería (`|`).

2. Explore la arquitectura:

```powershell
kubectl get nodes -o wide
kubectl get pods -n kube-system
kubectl api-resources | Select-Object -First 15
```

3. Despliegue y verifique:

```powershell
kubectl apply -f labs\lab02_multicontenedor_k8s\k8s\
kubectl -n chambaya rollout status deployment/kiosco
kubectl -n chambaya get deploy,rs,pods,svc,hpa,pdb -o wide
kubectl -n chambaya describe pod -l app=kiosco | Select-String -Pattern "Node:|Limits|Requests|Readiness"
```

Abra `http://localhost:30851`.

4. Autorreparación y actualización progresiva:

```powershell
kubectl -n chambaya delete pod -l app=kiosco --wait=false; kubectl -n chambaya get pods -w
kubectl -n chambaya set env deployment/kiosco VERSION=2
kubectl -n chambaya rollout history deployment/kiosco
kubectl -n chambaya rollout undo deployment/kiosco
```

5. Limpieza: `kubectl delete namespace chambaya` (y `docker rm -f k3s` si lo usó).

## 4. Verificación automática

```powershell
python -m pytest -k lab02 -v            # manifiestos y compose
python -m pytest -m docker -k lab02 -v  # balanceo y aislamiento reales
```

## 5. Entregables

1. Salidas de `docker compose ps`, del reparto de `X-Upstream` entre réplicas y del fallo de salida a Internet.
2. Salida de `kubectl get deploy,rs,pods,svc,hpa,pdb` y del `rollout history`.
3. Diagrama de la arquitectura desplegada: nodos, Pods, Service y flujo de una petición.
4. Respuestas:
   - ¿Por qué `maxUnavailable: 0` y la `readinessProbe` evitan cortes durante una actualización?
   - ¿Qué componente decide en qué nodo corre cada Pod y qué datos de `chambaya.yaml` usa?
   - Compare Azure Container Apps (usado en producción por chambaYA) con AKS: ¿qué partes de la arquitectura de Kubernetes administra Azure en cada caso?

## 6. Rúbrica

| Criterio | Peso |
|---|---|
| Plataforma Compose con balanceo y red interna | 25 % |
| Despliegue funcional en Kubernetes | 30 % |
| Autorreparación, rollout y rollback evidenciados | 20 % |
| Diagrama y respuestas | 25 % |
