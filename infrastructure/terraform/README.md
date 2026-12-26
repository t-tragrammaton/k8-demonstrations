# Terraform

## Status

| Path | Status |
| --- | --- |
| Local kind | Implemented with scripts, not Terraform |
| Azure AKS | Code only. Not applied or verified |

## Remote state

Do not keep AKS state on a laptop. Use an Azure Storage backend with a dedicated container, blob versioning, and Entra ID auth. Example:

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

The checked-in Azure environment currently uses local state so `terraform validate` can run without cloud credentials.

## Identity

Prefer GitHub OIDC to Azure workload identity. Do not store a long-lived client secret in GitHub Actions.

## Apply

This repository does not claim that AKS has been deployed. Apply only after you have a subscription, remote state, and a reviewed plan.
