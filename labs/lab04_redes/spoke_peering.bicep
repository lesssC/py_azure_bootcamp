// Peering spoke -> hub (se declara en el ámbito de la VNet spoke).
param spokeVnetName string
param hubVnetId string
param useRemoteGateways bool = false

resource spoke 'Microsoft.Network/virtualNetworks@2024-01-01' existing = {
  name: spokeVnetName
}

resource peering 'Microsoft.Network/virtualNetworks/virtualNetworkPeerings@2024-01-01' = {
  parent: spoke
  name: 'spoke-to-hub'
  properties: {
    remoteVirtualNetwork: { id: hubVnetId }
    allowVirtualNetworkAccess: true
    allowForwardedTraffic: true
    useRemoteGateways: useRemoteGateways
  }
}
