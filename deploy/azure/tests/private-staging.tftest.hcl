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
      rule.direction == "Inbound" && rule.access == "Deny" && rule.priority == 100 && rule.source_address_prefix == "*" && rule.destination_port_range == "*"
    ])
    error_message = "Staging must deny inbound traffic by default."
  }
}
