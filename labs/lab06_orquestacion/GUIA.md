# Guía de laboratorio 06 — Orquestación en la nube y gestión de nubes privadas y públicas

| Campo | Detalle |
|---|---|
| Unidad | Orquestación en Nube (temas 1 y 2) |
| Duración | 2 horas académicas |
| Modalidad | Parejas |
| Herramientas | Python 3.11+, Git, GitHub Actions, Azure CLI con Bicep, `kubectl` |
| Archivos | [reconciliador.py](reconciliador.py), [labs-ci.yml](../../.github/workflows/labs-ci.yml), [deploy.yml](../../.github/workflows/deploy.yml), [bicep/](../../bicep/) |

## 1. Objetivos

1. Clasificar los sistemas de orquestación: de contenedores, de infraestructura (IaC), de flujos de trabajo/CI-CD y de servicios (*service orchestration* frente a *choreography*).
2. Implementar y probar un bucle de reconciliación declarativo y compararlo con la orquestación imperativa.
3. Comparar la gestión de nubes públicas (Azure Resource Manager) y privadas (OpenStack, VMware vSphere, Kubernetes *on-premises*, Azure Stack HCI/Azure Arc).

## 2. Fundamento breve

| Tipo | Qué orquesta | Ejemplos | En este repositorio |
|---|---|---|---|
| Contenedores | Pods/réplicas sobre nodos | Kubernetes, Nomad, Docker Swarm, Container Apps | `k8s/chambaya.yaml`, Container Apps |
| Infraestructura (IaC) | Redes, VMs, PaaS | Bicep/ARM, Terraform, Pulumi, CloudFormation | `bicep/`, labs 04 y 05 |
| Configuración | Software dentro de VMs | Ansible, cloud-init, Chef, Puppet | `lab05_vm/cloud-init.yaml` |
| Flujos de trabajo / CI-CD | Pasos con dependencias (DAG) | GitHub Actions, Azure Pipelines, Airflow, Argo | `deploy.yml`, `labs-ci.yml` |
| Servicios | Llamadas entre microservicios | Durable Functions, Logic Apps, Step Functions | — |

**Declarativo:** se describe el estado final y el sistema calcula la diferencia (`terraform plan`, `az deployment what-if`, `kubectl diff`).
**Imperativo:** se describe la secuencia de comandos (`az vm create ...; az vm resize ...`).

## 3. Procedimiento

### Parte A — Bucle de reconciliación

```powershell
python labs\lab06_orquestacion\reconciliador.py
```

1. Identifique el **plan** inicial, la **autorreparación** tras `fallar()` y la **actualización** a `chambaya:1.1`.
2. Observe que en la actualización primero se crean réplicas nuevas y después se eliminan las antiguas (equivalente a `maxSurge`).
3. Modifique `main()` para declarar `replicas=0` en `exporter` y verifique que el controlador lo elimina.
4. Ejecute `python -m pytest -k lab06 -v`.

### Parte B — Orquestación declarativa de infraestructura

```powershell
az bicep build --file bicep\main.bicep --stdout | Out-Null
az deployment sub what-if -l westus -f bicep\main.bicep `
  -p resourceGroupName=rg-lab06-whatif sqlAdminPassword="<temporal>" containerImage=mcr.microsoft.com/k8se/quickstart:latest
```

El `what-if` muestra qué crearía, cambiaría o eliminaría ARM sin aplicar nada. Identifique las dependencias implícitas (`vnet` → `appSubnet` → `managedEnvironment` → `containerApp`).

### Parte C — Orquestación de flujos de trabajo (CI/CD)

1. Compare los dos flujos del repositorio:
   - [labs-ci.yml](../../.github/workflows/labs-ci.yml): valida Bicep y ejecuta pruebas en cada *push* o *pull request*.
   - [deploy.yml](../../.github/workflows/deploy.yml): inicia sesión en Azure por OIDC, construye la imagen, la publica en ACR y actualiza Container Apps.
2. En su *fork*, cree una rama, haga un cambio y abra un *pull request*; capture la ejecución de `Pruebas de laboratorios`.
3. Dibuje el DAG de pasos de `deploy.yml` e indique qué paso fallaría sin los secretos `AZURE_*`.

### Parte D — Nube pública vs. nube privada

Con la nube pública, liste lo que gestiona ARM:

```powershell
az group list -o table
az resource list -g rg-redsosten-student -o table
```

Para la nube privada, revise el equivalente en OpenStack (no requiere instalarlo):

| Operación | Azure (pública) | OpenStack (privada) |
|---|---|---|
| Identidad | Entra ID | Keystone |
| Cómputo | `az vm create` | `openstack server create` (Nova) |
| Red | `az network vnet create` | `openstack network create` (Neutron) |
| Almacenamiento de bloques | Managed Disks | Cinder |
| Imágenes | Compute Gallery | Glance |
| IaC | Bicep/ARM | Heat |
| Orquestación de contenedores | AKS / Container Apps | Magnum / Kubernetes propio |

Investigue cómo **Azure Arc** permite gestionar clústeres de Kubernetes y servidores *on-premises* desde ARM (modelo híbrido) y cómo **Terraform** gestiona varias nubes con un mismo lenguaje (multinube).

## 4. Entregables

1. Salida de `reconciliador.py` modificada y de las pruebas.
2. Resultado de `what-if` con las dependencias identificadas.
3. Captura de la ejecución del flujo de CI y DAG de `deploy.yml`.
4. Cuadro comparativo de los cinco tipos de orquestación con un ejemplo propio de cada uno.
5. Ensayo breve (una página): ¿qué debería tener en cuenta una municipalidad que quiera operar chambaYA en una nube privada propia en vez de Azure? Considere costos de capital y operación, soberanía de datos, personal y elasticidad.

## 5. Rúbrica

| Criterio | Peso |
|---|---|
| Reconciliador modificado y probado | 25 % |
| What-if y CI/CD evidenciados | 30 % |
| Comparación pública/privada/híbrida | 20 % |
| Ensayo | 25 % |
