// Laboratorio 05: máquina virtual Linux (IaaS) que ejecuta chambaYA en Docker.
// Validación: az bicep build --file labs/lab05_vm/vm.bicep
// Despliegue:  az deployment group create -g <rg> -f labs/lab05_vm/vm.bicep `
//                -p adminPublicKey="<ssh-ed25519 ...>" allowedSshCidr="<tu-ip>/32"

@description('Región del despliegue.')
param location string = resourceGroup().location

@description('Tamaño de la VM. Las series B y Basv2 son burstable (bajo costo); use la que tenga cupo en su región.')
@allowed(['Standard_B1s', 'Standard_B2s', 'Standard_B2ats_v2', 'Standard_B2als_v2', 'Standard_D2s_v5'])
param vmSize string = 'Standard_B1s'

@description('Usuario administrador.')
param adminUsername string = 'azureuser'

@description('Clave pública SSH. No se usan contraseñas.')
@secure()
param adminPublicKey string

@description('CIDR autorizado para SSH, por ejemplo 200.10.20.30/32.')
param allowedSshCidr string

@description('Imagen de contenedor pública o de ACR a ejecutar.')
param containerImage string = 'mcr.microsoft.com/k8se/quickstart:latest'

@description('Tamaño del disco del SO en GiB.')
@minValue(30)
param osDiskSizeGB int = 30

var prefix = 'lab05-chambaya'
var cloudInit = replace(loadTextContent('cloud-init.yaml'), '__IMAGE__', containerImage)

resource nsg 'Microsoft.Network/networkSecurityGroups@2024-01-01' = {
  name: 'nsg-${prefix}'
  location: location
  properties: {
    securityRules: [
      {
        name: 'AllowSshFromAdmin'
        properties: {
          priority: 100
          direction: 'Inbound'
          access: 'Allow'
          protocol: 'Tcp'
          sourceAddressPrefix: allowedSshCidr
          sourcePortRange: '*'
          destinationAddressPrefix: '*'
          destinationPortRange: '22'
        }
      }
      {
        name: 'AllowKiosco'
        properties: {
          priority: 110
          direction: 'Inbound'
          access: 'Allow'
          protocol: 'Tcp'
          sourceAddressPrefix: 'Internet'
          sourcePortRange: '*'
          destinationAddressPrefix: '*'
          destinationPortRange: '8501'
        }
      }
    ]
  }
}

resource vnet 'Microsoft.Network/virtualNetworks@2024-01-01' = {
  name: 'vnet-${prefix}'
  location: location
  properties: {
    addressSpace: { addressPrefixes: ['10.50.0.0/16'] }
    subnets: [
      {
        name: 'snet-vm'
        properties: {
          addressPrefix: '10.50.1.0/24'
          networkSecurityGroup: { id: nsg.id }
        }
      }
    ]
  }
}

resource publicIp 'Microsoft.Network/publicIPAddresses@2024-01-01' = {
  name: 'pip-${prefix}'
  location: location
  sku: { name: 'Standard' }
  properties: {
    publicIPAllocationMethod: 'Static'
    dnsSettings: { domainNameLabel: '${prefix}-${uniqueString(resourceGroup().id)}' }
  }
}

resource nic 'Microsoft.Network/networkInterfaces@2024-01-01' = {
  name: 'nic-${prefix}'
  location: location
  properties: {
    ipConfigurations: [
      {
        name: 'ipconfig1'
        properties: {
          subnet: { id: vnet.properties.subnets[0].id }
          privateIPAllocationMethod: 'Dynamic'
          publicIPAddress: { id: publicIp.id }
        }
      }
    ]
  }
}

resource vm 'Microsoft.Compute/virtualMachines@2024-07-01' = {
  name: 'vm-${prefix}'
  location: location
  identity: { type: 'SystemAssigned' }
  properties: {
    hardwareProfile: { vmSize: vmSize }
    osProfile: {
      computerName: 'chambaya-vm'
      adminUsername: adminUsername
      customData: base64(cloudInit)
      linuxConfiguration: {
        disablePasswordAuthentication: true
        ssh: {
          publicKeys: [
            {
              path: '/home/${adminUsername}/.ssh/authorized_keys'
              keyData: adminPublicKey
            }
          ]
        }
      }
    }
    storageProfile: {
      imageReference: {
        publisher: 'Canonical'
        offer: 'ubuntu-24_04-lts'
        sku: 'server'
        version: 'latest'
      }
      osDisk: {
        createOption: 'FromImage'
        diskSizeGB: osDiskSizeGB
        managedDisk: { storageAccountType: 'StandardSSD_LRS' }
      }
    }
    networkProfile: { networkInterfaces: [{ id: nic.id }] }
    diagnosticsProfile: { bootDiagnostics: { enabled: true } }
  }
}

resource autoShutdown 'Microsoft.DevTestLab/schedules@2018-09-15' = {
  name: 'shutdown-computevm-${vm.name}'
  location: location
  properties: {
    status: 'Enabled'
    taskType: 'ComputeVmShutdownTask'
    dailyRecurrence: { time: '2200' }
    timeZoneId: 'SA Pacific Standard Time'
    targetResourceId: vm.id
  }
}

output publicFqdn string = publicIp.properties.dnsSettings.fqdn
output kioscoUrl string = 'http://${publicIp.properties.dnsSettings.fqdn}:8501'
output principalId string = vm.identity.principalId
