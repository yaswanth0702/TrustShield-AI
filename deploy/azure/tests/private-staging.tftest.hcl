mock_provider "azurerm" {}

variables {
  subscription_id = "11111111-1111-4111-8111-111111111111"
  location        = "eastus"
  vm_size         = "Standard_B2s"
}

run "credit_approval_required" {
  command         = plan
  expect_failures = [azurerm_resource_group.staging]
}

run "private_staging" {
  command = plan
  variables {
    approved_credit_use = true
  }

  assert {
    condition     = azurerm_subnet.staging.default_outbound_access_enabled == false
    error_message = "Staging must disable default outbound access."
  }

  assert {
    condition     = one(azurerm_network_interface.staging.ip_configuration).public_ip_address_id == null || one(azurerm_network_interface.staging.ip_configuration).public_ip_address_id == ""
    error_message = "The staging NIC must have only a private address."
  }

  assert {
    condition = anytrue([for rule in azurerm_network_security_group.staging.security_rule :
      rule.direction == "Inbound" && rule.access == "Deny" && rule.priority == 110 && rule.source_address_prefix == "*" && rule.destination_port_range == "*"
    ])
    error_message = "Staging must deny inbound traffic by default."
  }
}

run "private_management" {
  command = plan
  variables {
    approved_credit_use = true
    host_image_id       = "/subscriptions/11111111-1111-4111-8111-111111111111/resourceGroups/images/providers/Microsoft.Compute/images/offline-linux"
    management_peer = {
      resource_group = "management"
      network        = "admin-vnet"
      operator_ipv4  = "10.12.1.7"
    }
  }
  override_data {
    target = data.azurerm_virtual_network.management[0]
    values = {
      id = "/subscriptions/11111111-1111-4111-8111-111111111111/resourceGroups/management/providers/Microsoft.Network/virtualNetworks/admin-vnet"
    }
  }
  assert {
    condition = length(azurerm_virtual_network_peering.to_management) == 1 && length(azurerm_virtual_network_peering.to_staging) == 1 && (
      length([for rule in azurerm_network_security_group.staging.security_rule : rule if rule.access == "Allow"]) == 1
    ) && anytrue([for rule in azurerm_network_security_group.staging.security_rule :
      rule.access == "Allow" && rule.priority == 100 && rule.direction == "Inbound" && rule.protocol == "Tcp" && rule.source_address_prefix == "10.12.1.7/32" && rule.destination_port_range == "22"
    ])
    error_message = "Only the specified private management host may initiate SSH."
  }
  assert {
    condition     = azurerm_linux_virtual_machine.staging.source_image_id == var.host_image_id
    error_message = "Offline staging must use the selected prebuilt image."
  }
}

run "reject_public_management_host" {
  command = plan
  variables {
    approved_credit_use = true
    management_peer = {
      resource_group = "management"
      network        = "admin-vnet"
      operator_ipv4  = "203.0.113.10"
    }
  }
  expect_failures = [var.management_peer]
}
