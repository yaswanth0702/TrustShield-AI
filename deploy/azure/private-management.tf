variable "management_peer" {
  description = "Optional existing management VNet in this subscription and the private IPv4 address of its SSH client."
  type = object({
    resource_group = string
    network        = string
    operator_ipv4  = string
  })
  default = null

  validation {
    condition = var.management_peer == null ? true : (
      can(cidrnetmask("${var.management_peer.operator_ipv4}/32")) &&
      can(regex("^(10\\.|172\\.(1[6-9]|2[0-9]|3[01])\\.|192\\.168\\.)", var.management_peer.operator_ipv4)) &&
      trimspace(var.management_peer.resource_group) != "" && trimspace(var.management_peer.network) != ""
    )
    error_message = "Supply an existing management VNet and a single RFC 1918 IPv4 address."
  }
}

variable "host_image_id" {
  description = "Optional reviewed Linux VM image with Docker, Compose, Python, Bash, OpenSSL and Git installed for offline bootstrap."
  type        = string
  default     = null
  validation {
    condition = var.host_image_id == null ? true : can(regex(
      "(?i)^/subscriptions/[0-9a-f-]+/resourceGroups/[^/]+/providers/Microsoft\\.Compute/(images/[^/]+|galleries/[^/]+/images/[^/]+/versions/[^/]+)$",
      var.host_image_id
    ))
    error_message = "Use a managed image ID or a specific Azure Compute Gallery image version."
  }
}

data "azurerm_virtual_network" "management" {
  count               = var.management_peer == null ? 0 : 1
  name                = var.management_peer.network
  resource_group_name = var.management_peer.resource_group
}

resource "azurerm_virtual_network_peering" "to_management" {
  count                     = var.management_peer == null ? 0 : 1
  name                      = "staging-to-management"
  resource_group_name       = azurerm_resource_group.staging.name
  virtual_network_name      = azurerm_virtual_network.staging.name
  remote_virtual_network_id = data.azurerm_virtual_network.management[0].id
  allow_forwarded_traffic   = false
}

resource "azurerm_virtual_network_peering" "to_staging" {
  count                     = var.management_peer == null ? 0 : 1
  name                      = "management-to-trustshield-staging"
  resource_group_name       = var.management_peer.resource_group
  virtual_network_name      = var.management_peer.network
  remote_virtual_network_id = azurerm_virtual_network.staging.id
  allow_forwarded_traffic   = false
  depends_on                = [azurerm_virtual_network_peering.to_management]
}
