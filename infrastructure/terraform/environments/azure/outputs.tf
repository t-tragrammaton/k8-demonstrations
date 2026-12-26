output "cluster_name" {
  value = module.aks.cluster_name
}

output "kube_config_command" {
  value = "az aks get-credentials --resource-group ${var.resource_group_name} --name ${var.cluster_name}"
}
