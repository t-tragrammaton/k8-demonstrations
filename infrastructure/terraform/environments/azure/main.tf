resource "azurerm_resource_group" "this" {
  name     = var.resource_group_name
  location = var.location
}

module "aks" {
  source                          = "../../modules/aks"
  resource_group_name             = azurerm_resource_group.this.name
  location                        = azurerm_resource_group.this.location
  cluster_name                    = var.cluster_name
  node_count                      = var.node_count
  node_vm_size                    = var.node_vm_size
  api_server_authorized_ip_ranges = var.api_server_authorized_ip_ranges
}
