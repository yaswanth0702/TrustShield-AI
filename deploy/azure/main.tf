terraform {
  required_version = ">= 1.6"
  required_providers {
    azurerm = {
      source = "hashicorp/azurerm"
      version = "~> 4.0"
    }
  }
}
provider "azurerm" {
  features {}
  subscription_id = var.subscription_id
}
variable "subscription_id" { type = string }
variable "location" { type = string }
variable "vm_size" { type = string }
variable "ssh_public_key" { type = string }
variable "approved_credit_use" {
  type = bool
  default = false
}
resource "azurerm_resource_group" "staging" {
  name = "trustshield-private-staging"
  location = var.location
  tags = { project = "trustshield", environment = "staging" }
  lifecycle {
    precondition {
      condition = var.approved_credit_use
      error_message = "Review remaining credits, quota and total cost; explicit approval required."
    }
  }
}
resource "azurerm_virtual_network" "staging" {
  name = "trustshield-private"
  address_space = ["10.76.0.0/16"]
  location = azurerm_resource_group.staging.location
  resource_group_name = azurerm_resource_group.staging.name
}
resource "azurerm_subnet" "staging" {
  name = "staging"
  resource_group_name = azurerm_resource_group.staging.name
  virtual_network_name = azurerm_virtual_network.staging.name
  address_prefixes = ["10.76.1.0/24"]
  default_outbound_access_enabled = false
}
resource "azurerm_network_security_group" "staging" {
  name = "trustshield-isolated"
  location = azurerm_resource_group.staging.location
  resource_group_name = azurerm_resource_group.staging.name
  dynamic "security_rule" {
    for_each = var.management_peer == null ? [] : [var.management_peer]
    content {
      name                       = "ssh-from-management-host"
      priority                   = 100
      direction                  = "Inbound"
      access                     = "Allow"
      protocol                   = "Tcp"
      source_port_range          = "*"
      destination_port_range     = "22"
      source_address_prefix      = "${security_rule.value.operator_ipv4}/32"
      destination_address_prefix = "10.76.1.0/24"
    }
  }
  security_rule {
    name = "deny-inbound"
    priority = 110
    direction = "Inbound"
    access = "Deny"
    protocol = "*"
    source_port_range = "*"
    destination_port_range = "*"
    source_address_prefix = "*"
    destination_address_prefix = "*"
  }
}
resource "azurerm_network_interface" "staging" {
  name = "trustshield-nic"
  location = azurerm_resource_group.staging.location
  resource_group_name = azurerm_resource_group.staging.name
  ip_configuration {
    name = "private"
    subnet_id = azurerm_subnet.staging.id
    private_ip_address_allocation = "Dynamic"
  }
}
resource "azurerm_network_interface_security_group_association" "staging" {
  network_interface_id = azurerm_network_interface.staging.id
  network_security_group_id = azurerm_network_security_group.staging.id
}
resource "azurerm_linux_virtual_machine" "staging" {
  name = "trustshield-staging"
  resource_group_name = azurerm_resource_group.staging.name
  location = azurerm_resource_group.staging.location
  size = var.vm_size
  admin_username = "trustshieldadmin"
  disable_password_authentication = true
  network_interface_ids = [azurerm_network_interface.staging.id]
  admin_ssh_key {
    username = "trustshieldadmin"
    public_key = var.ssh_public_key
  }
  os_disk {
    caching = "ReadWrite"
    storage_account_type = "StandardSSD_LRS"
    disk_size_gb = 64
  }
  source_image_id = var.host_image_id
  dynamic "source_image_reference" {
    for_each = var.host_image_id == null ? [1] : []
    content {
      publisher = "Canonical"
      offer = "ubuntu-24_04-lts"
      sku = "server"
      version = "latest"
    }
  }
  boot_diagnostics {}
}
output "private_ip" {
  value = azurerm_network_interface.staging.private_ip_address
}
