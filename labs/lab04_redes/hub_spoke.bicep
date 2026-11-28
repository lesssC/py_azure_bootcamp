// Laboratorio 04: topología hub-and-spoke y conexión red privada <-> pública/on-premises.
//
// - Hub: GatewaySubnet (VPN), AzureBastionSubnet y snet-shared.
// - Spoke: una VNet existente (por ejemplo vnet-redsosten, 10.0.0.0/16) o una nueva.
// - Peering bidireccional hub <-> spoke.
// - NAT Gateway: salida a Internet con IP pública fija desde una subred privada.
// - VPN site-to-site opcional (deployVpn=true) hacia una red local simulada.
//
// Validación sin costo:  az bicep build --file labs/lab04_redes/hub_spoke.bicep
// Simulación del plan:   az deployment group what-if -g <rg> -f labs/lab04_redes/hub_spoke.bicep

param location string = resourceGroup().location

@description('Nombre de una VNet spoke existente en el mismo grupo. Vacío crea un spoke nuevo.')
param existingSpokeVnetName string = ''

param hubPrefix string = '10.100.0.0/16'
param newSpokePrefix string = '10.1.0.0/16'

@description('Crear VPN Gateway (tarda ~30 min y tiene costo por hora).')
param deployVpn bool = false

@description('IP pública del router on-premises (solo si deployVpn=true).')
param onPremPublicIp string = '203.0.113.10'
param onPremPrefix string = '192.168.0.0/16'

@secure()
@description('Clave compartida IPsec (solo si deployVpn=true).')
param vpnSharedKey string = ''

var useExistingSpoke = !empty(existingSpokeVnetName)
var spokeName = useExistingSpoke ? existingSpokeVnetName : 'vnet-spoke-lab04'

resource hub 'Microsoft.Network/virtualNetworks@2024-01-01' = {
  name: 'vnet-hub-lab04'
  location: location
  properties: {
    addressSpace: { addressPrefixes: [hubPrefix] }
    subnets: [
      { name: 'GatewaySubnet', properties: { addressPrefix: cidrSubnet(hubPrefix, 27, 0) } }
      { name: 'AzureBastionSubnet', properties: { addressPrefix: cidrSubnet(hubPrefix, 26, 1) } }
      { name: 'snet-shared', properties: { addressPrefix: cidrSubnet(hubPrefix, 24, 1) } }
    ]
  }
}

resource natIp 'Microsoft.Network/publicIPAddresses@2024-01-01' = {
  name: 'pip-nat-lab04'
  location: location
  sku: { name: 'Standard' }
  properties: { publicIPAllocationMethod: 'Static' }
}

resource natGateway 'Microsoft.Network/natGateways@2024-01-01' = {
  name: 'nat-lab04'
  location: location
  sku: { name: 'Standard' }
  properties: {
    idleTimeoutInMinutes: 4
    publicIpAddresses: [{ id: natIp.id }]
  }
}

resource newSpoke 'Microsoft.Network/virtualNetworks@2024-01-01' = if (!useExistingSpoke) {
  name: 'vnet-spoke-lab04'
  location: location
  properties: {
    addressSpace: { addressPrefixes: [newSpokePrefix] }
    subnets: [
      {
        name: 'snet-workload'
        properties: {
          addressPrefix: cidrSubnet(newSpokePrefix, 24, 0)
          natGateway: { id: natGateway.id }
        }
      }
      {
        name: 'snet-private'
        properties: {
          addressPrefix: cidrSubnet(newSpokePrefix, 24, 1)
          privateEndpointNetworkPolicies: 'Enabled'
        }
      }
    ]
  }
}

var spokeId = resourceId('Microsoft.Network/virtualNetworks', spokeName)

resource vpnIp 'Microsoft.Network/publicIPAddresses@2024-01-01' = if (deployVpn) {
  name: 'pip-vpngw-lab04'
  location: location
  sku: { name: 'Standard' }
  properties: { publicIPAllocationMethod: 'Static' }
}

resource vpnGateway 'Microsoft.Network/virtualNetworkGateways@2024-01-01' = if (deployVpn) {
  name: 'vpngw-lab04'
  location: location
  properties: {
    gatewayType: 'Vpn'
    vpnType: 'RouteBased'
    sku: { name: 'VpnGw1AZ', tier: 'VpnGw1AZ' }
    ipConfigurations: [
      {
        name: 'gwconfig'
        properties: {
          subnet: { id: '${hub.id}/subnets/GatewaySubnet' }
          publicIPAddress: { id: vpnIp.id }
        }
      }
    ]
  }
}

resource localGateway 'Microsoft.Network/localNetworkGateways@2024-01-01' = if (deployVpn) {
  name: 'lng-onprem-lab04'
  location: location
  properties: {
    gatewayIpAddress: onPremPublicIp
    localNetworkAddressSpace: { addressPrefixes: [onPremPrefix] }
  }
}

resource s2s 'Microsoft.Network/connections@2024-01-01' = if (deployVpn) {
  name: 'cn-s2s-lab04'
  location: location
  properties: {
    connectionType: 'IPsec'
    virtualNetworkGateway1: { id: vpnGateway.id, properties: {} }
    localNetworkGateway2: { id: localGateway.id, properties: {} }
    sharedKey: vpnSharedKey
  }
}

resource hubToSpoke 'Microsoft.Network/virtualNetworks/virtualNetworkPeerings@2024-01-01' = {
  parent: hub
  name: 'hub-to-${spokeName}'
  properties: {
    remoteVirtualNetwork: { id: spokeId }
    allowVirtualNetworkAccess: true
    allowForwardedTraffic: true
    allowGatewayTransit: deployVpn
  }
  dependsOn: [newSpoke, vpnGateway]
}

module spokeToHub 'spoke_peering.bicep' = {
  name: 'spoke-to-hub'
  params: {
    spokeVnetName: spokeName
    hubVnetId: hub.id
    useRemoteGateways: deployVpn
  }
  dependsOn: [newSpoke, vpnGateway, hubToSpoke]
}

output hubVnetId string = hub.id
output spokeVnetId string = spokeId
output natPublicIp string = natIp.properties.ipAddress
