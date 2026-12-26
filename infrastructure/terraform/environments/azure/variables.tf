variable "location" {
  type        = string
  description = "Azure region for the optional AKS environment."
  default     = "eastus"
}

variable "resource_group_name" {
  type        = string
  description = "Resource group name."
  default     = "docproc-aks"
}

variable "cluster_name" {
  type        = string
  description = "AKS cluster name."
  default     = "docproc"
}

variable "node_count" {
  type        = number
  description = "Default node pool size."
  default     = 2

  validation {
    condition     = var.node_count >= 2
    error_message = "Use at least two nodes so a single node drain does not take the API offline."
  }
}

variable "node_vm_size" {
  type        = string
  description = "AKS node VM size."
  default     = "Standard_D2s_v5"
}

variable "api_server_authorized_ip_ranges" {
  type        = list(string)
  description = "CIDR ranges allowed to reach the AKS API server. Required at apply time."
}
