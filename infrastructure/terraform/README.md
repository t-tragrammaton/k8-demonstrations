# Terraform

Local kind clusters are created with the scripts in `scripts/`. The Azure environment in `environments/azure` provisions AKS with the module in `modules/aks`.

## Remote state

Keep AKS state in Azure Storage with a dedicated container, blob versioning, and Entra ID auth. Example:

```hcl
terraform {
  backend "azurerm" {
    resource_group_name  = "tfstate"
    storage_account_name = "docproctfstate"
    container_name       = "tfstate"
    key                  = "aks.tfstate"
    use_azuread_auth     = true
  }
}
```

The checked-in Azure environment uses local state so `terraform validate` can run without cloud credentials.

## Identity

Prefer GitHub OIDC to Azure workload identity. Keep long-lived client secrets out of GitHub Actions.

## Apply

```bash
cd infrastructure/terraform/environments/azure
terraform init
terraform plan -var='api_server_authorized_ip_ranges=["203.0.113.10/32"]'
terraform apply -var='api_server_authorized_ip_ranges=["203.0.113.10/32"]'
```

Replace `203.0.113.10/32` with the CIDR ranges that should reach the AKS API server. The module rejects an empty list and `0.0.0.0/0`.

Point `helm/platform/values-azure.yaml` at the published API and worker images, then install the chart against the AKS kubeconfig.
