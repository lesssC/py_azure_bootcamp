# Guía de laboratorio 04 — Redes virtuales, topologías y conexión privada/pública

| Campo | Detalle |
|---|---|
| Unidad | Infraestructura en Nube (temas 1, 2 y 3) |
| Duración | 3 horas académicas |
| Modalidad | Individual |
| Herramientas | Python 3.11+, Docker, Azure CLI 2.6x con Bicep; opcional: suscripción Azure for Students |
| Archivos | [plan_direccionamiento.py](plan_direccionamiento.py), [hub_spoke.bicep](hub_spoke.bicep), [spoke_peering.bicep](spoke_peering.bicep), [bicep/modules/resources.bicep](../../bicep/modules/resources.bicep) |

## 1. Objetivos

1. Diseñar un plan de direccionamiento CIDR sin solapamientos y calcular hosts utilizables en Azure.
2. Comparar topologías de red en la nube: plana, segmentada por subredes, *hub-and-spoke* y malla (*mesh*).
3. Configurar mecanismos de conexión entre redes privadas y públicas: IP pública, NAT Gateway, Private Endpoint, peering, VPN site-to-site/point-to-site y ExpressRoute.

## 2. Fundamento breve

Una **red virtual (VNet/VPC)** es una red de capa 3 definida por software sobre la red física del proveedor. Se divide en **subredes**; cada subred puede tener un **NSG** (firewall con estado de capa 4) y una **tabla de rutas (UDR)**. Azure reserva 5 direcciones por subred.

| Mecanismo | Dirección | Uso en chambaYA |
|---|---|---|
| Entrada pública (ingress) de Container Apps | Internet → app | URL pública del kiosco |
| Integración VNet (`snet-app` 10.0.0.0/23) | app → recursos privados | Salida de la app hacia SQL |
| Private Endpoint (`snet-db` 10.0.2.0/24) + DNS privado | VNet → servicio PaaS | SQL sin acceso público |
| NSG `nsg-redsosten-db` | filtrado L4 | Niega entrada desde Internet |
| NAT Gateway | subred privada → Internet | Salida con IP fija (lab, `hub_spoke.bicep`) |
| VNet peering | VNet ↔ VNet | Hub ↔ spoke (lab) |
| VPN Gateway / ExpressRoute | on-premises ↔ VNet | Sede física ↔ nube (lab, opcional) |

```text
                 Internet
                    │
         ┌──────────┴──────────┐
         │ VNet hub 10.100/16   │── VPN S2S (IPsec) ──► red local 192.168/16
         │ GatewaySubnet  /27   │
         │ AzureBastion   /26   │
         └───────┬───────┬──────┘
          peering│       │peering
   ┌─────────────┴─┐   ┌─┴──────────────────────┐
   │ spoke lab 10.1│   │ spoke chambaYA 10.0/16  │
   │ snet-workload │   │ snet-app /23 → snet-db  │
   │   + NAT GW    │   │ /24 (Private Endpoint)  │
   └───────────────┘   └─────────────────────────┘
```

## 3. Procedimiento

### Parte A — Plan de direccionamiento

```powershell
python labs\lab04_redes\plan_direccionamiento.py
```

El script lee las subredes reales del Bicep del proyecto, calcula hosts utilizables y detecta solapamientos.
Modifique el diccionario `plan` para añadir una red `10.0.128.0/17` y observe el conflicto que bloquearía un peering.

### Parte B — Topologías simuladas con redes de Docker

Simule una subred pública y una privada en el mismo anfitrión:

```powershell
docker network create --subnet 172.30.1.0/24 publica
docker network create --subnet 172.30.2.0/24 --internal privada
docker run -d --name bd --network privada nginx:1.27-alpine
docker run -d --name web --network publica -p 8088:80 nginx:1.27-alpine
docker network connect privada web                         # "web" es el único puente
docker exec web wget -qO- http://bd | Select-String Welcome  # web → bd: permitido
docker exec bd wget -qO- -T 3 http://example.com             # bd → Internet: bloqueado
docker network inspect privada --format "{{range .Containers}}{{.Name}} {{.IPv4Address}}{{println}}{{end}}"
docker rm -f web bd; docker network rm publica privada
```

Relacione `--internal` con un NSG que niega salida a Internet y el contenedor `web` con un *bastion* o un *reverse proxy*.

### Parte C — Hub-and-spoke como código

Valide la plantilla sin costo:

```powershell
az bicep build --file labs\lab04_redes\hub_spoke.bicep --stdout | Out-Null
```

Con una suscripción, simule y despliegue (sin VPN, que tarda unos 30 minutos y cobra por hora):

```powershell
az group create -n rg-lab04-redes -l eastus2
az deployment group what-if -g rg-lab04-redes -f labs\lab04_redes\hub_spoke.bicep
az deployment group create -g rg-lab04-redes -f labs\lab04_redes\hub_spoke.bicep
az network vnet peering list -g rg-lab04-redes --vnet-name vnet-hub-lab04 -o table
```

Para conectar el hub con la VNet existente de chambaYA, despliegue en `rg-redsosten-student` con `-p existingSpokeVnetName=vnet-redsosten`.

### Parte D — Conexión privada y pública en la infraestructura real del proyecto

Revise en [resources.bicep](../../bicep/modules/resources.bicep): `vnet`, `nsg`, `appSubnet`, `dbSubnet`, `sqlPrivateEndpoint`, `privateDnsZone` y `publicNetworkAccess: 'Disabled'` de SQL. Si el entorno está desplegado:

```powershell
az network private-endpoint show -g rg-redsosten-student -n pe-sql-redsosten --query "customDnsConfigs"
az network nsg rule list -g rg-redsosten-student --nsg-name nsg-redsosten-db -o table
```

### Limpieza

```powershell
az group delete -n rg-lab04-redes --yes --no-wait
```

## 4. Verificación automática

```powershell
python -m pytest -k lab04 -v
```

## 5. Entregables

1. Tabla del plan de direccionamiento (VNet, subred, CIDR, hosts utilizables, función).
2. Evidencia de la simulación pública/privada con Docker.
3. Salida de `what-if` o del despliegue y de la lista de peerings.
4. Respuestas:
   - ¿Por qué un NSG no sustituye a un Private Endpoint? (pista: el README del proyecto lo menciona).
   - ¿Por qué el peering de VNet no es transitivo y cómo lo resuelve un hub con Azure Firewall o Virtual WAN?
   - Compare VPN site-to-site, point-to-site y ExpressRoute en latencia, ancho de banda, costo y seguridad.

## 6. Rúbrica

| Criterio | Peso |
|---|---|
| Plan de direccionamiento correcto | 25 % |
| Simulación de topología con Docker | 20 % |
| Plantilla hub-spoke validada o desplegada | 30 % |
| Respuestas | 25 % |
