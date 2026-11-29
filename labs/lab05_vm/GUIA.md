# Guía de laboratorio 05 — Máquinas virtuales en la nube

| Campo | Detalle |
|---|---|
| Unidad | Infraestructura en Nube (tema 4) |
| Duración | 2 horas académicas |
| Modalidad | Individual |
| Herramientas | Azure CLI con Bicep, cliente SSH (incluido en Windows 10/11), suscripción Azure for Students |
| Archivos | [vm.bicep](vm.bicep), [cloud-init.yaml](cloud-init.yaml) |

## 1. Objetivos

1. Explicar la virtualización por hipervisor (tipo 1 y tipo 2) y compararla con los contenedores del laboratorio 01.
2. Aprovisionar una VM Linux como código: tamaño, imagen, disco administrado, NIC, IP pública, NSG e identidad administrada.
3. Automatizar la configuración inicial con *cloud-init* para ejecutar chambaYA en Docker sobre IaaS.

## 2. Fundamento breve

| Aspecto | Máquina virtual (IaaS) | Contenedor (CaaS/PaaS) |
|---|---|---|
| Aislamiento | Hipervisor; kernel propio por VM | Kernel compartido; namespaces y cgroups |
| Arranque | Decenas de segundos a minutos | Milisegundos a segundos |
| Tamaño | GB (SO completo) | MB (solo la aplicación y sus bibliotecas) |
| Responsabilidad del usuario | SO, parches, runtime y aplicación | Imagen de la aplicación |
| Escalado en Azure | VM Scale Sets | Container Apps, AKS |

Familias de tamaños en Azure: **B** (*burstable*, créditos de CPU), **D** (propósito general), **E** (memoria), **F** (cómputo), **N** (GPU). Discos: Standard HDD, Standard SSD, Premium SSD v1/v2 y Ultra Disk.

## 3. Procedimiento

1. Genere una clave SSH y obtenga su IP pública:

```powershell
ssh-keygen -t ed25519 -f $HOME\.ssh\lab05 -N '""'
$miIp = (Invoke-RestMethod https://api.ipify.org) + "/32"
```

2. Valide la plantilla y revise cómo `loadTextContent` incrusta `cloud-init.yaml` en `customData`:

```powershell
az bicep build --file labs\lab05_vm\vm.bicep --stdout | Out-Null
```

3. Despliegue (la plantilla programa apagado diario a las 22:00).
   Las suscripciones Azure for Students solo permiten algunas regiones y no siempre hay capacidad para todos los tamaños. Antes de crear la VM, valide la combinación de región y tamaño; en este laboratorio funcionó `northcentralus` con `Standard_B2ats_v2`:

```powershell
az group create -n rg-lab05-vm -l westus
az deployment group validate -g rg-lab05-vm -f labs\lab05_vm\vm.bicep `
  -p location=northcentralus vmSize=Standard_B2ats_v2 `
  -p adminPublicKey="$(Get-Content $HOME\.ssh\lab05.pub)" allowedSshCidr=$miIp --query properties.provisioningState
az deployment group create -g rg-lab05-vm -n vm -f labs\lab05_vm\vm.bicep `
  -p location=northcentralus vmSize=Standard_B2ats_v2 `
  -p adminPublicKey="$(Get-Content $HOME\.ssh\lab05.pub)" allowedSshCidr=$miIp `
  -p containerImage=mcr.microsoft.com/k8se/quickstart:latest `
  --query properties.outputs
```

Si la validación responde `SkuNotAvailable` (sin capacidad), `RequestDisallowedByAzure` (región no permitida) o `QuotaExceeded` (sin cupo de vCPU), pruebe otra combinación. `az vm list-usage -l <region> -o table` muestra el cupo por familia de tamaños.

Para ejecutar chambaYA, publique `chambaya:lab` en su ACR o Docker Hub y pase esa imagen en `containerImage`.

4. Conéctese y verifique la configuración automática:

```powershell
$fqdn = az deployment group show -g rg-lab05-vm -n vm --query properties.outputs.publicFqdn.value -o tsv
ssh -i $HOME\.ssh\lab05 azureuser@$fqdn "cloud-init status --wait; docker ps; nproc; free -h; df -h /; lsblk"
```

5. Escalado vertical (cambio de tamaño) y su efecto:

```powershell
az vm list-vm-resize-options -g rg-lab05-vm -n vm-lab05-chambaya -o table
az vm resize -g rg-lab05-vm -n vm-lab05-chambaya --size Standard_B2als_v2
ssh -i $HOME\.ssh\lab05 azureuser@$fqdn "nproc; free -h"
```

Anote el tiempo de indisponibilidad durante el `resize`.

6. Ciclo de vida y costos:

```powershell
az vm deallocate -g rg-lab05-vm -n vm-lab05-chambaya    # deja de cobrar cómputo, no el disco
az vm start -g rg-lab05-vm -n vm-lab05-chambaya
az group delete -n rg-lab05-vm --yes --no-wait
```

## 4. Verificación automática

```powershell
az bicep build --file labs\lab05_vm\vm.bicep --stdout | Out-Null; $LASTEXITCODE
python -m pytest -v -k "lab05"
```

## 5. Entregables

1. Salida del despliegue (`outputs`) y de los comandos SSH.
2. Tabla antes/después del `resize` (vCPU, RAM, tiempo de corte).
3. Comparación medida: tiempo de arranque de la VM vs. tiempo de arranque del contenedor del laboratorio 01.
4. Respuestas:
   - ¿Qué diferencia hay entre detener (`stop`) y desasignar (`deallocate`) una VM en costos?
   - ¿Por qué la plantilla deshabilita la autenticación por contraseña y limita SSH a una IP?
   - ¿En qué casos elegiría una VM en lugar de Container Apps para chambaYA?

## 6. Rúbrica

| Criterio | Peso |
|---|---|
| Plantilla validada y VM desplegada | 35 % |
| cloud-init verificado | 20 % |
| Escalado vertical y ciclo de vida | 20 % |
| Respuestas | 25 % |
