variable "resource_group_name" {
  type = string
}

variable "location" {
  type = string
}

variable "cluster_name" {
  type = string
}

variable "node_count" {
  type = number
}

variable "node_vm_size" {
  type = string
}

variable "api_server_authorized_ip_ranges" {
  type        = list(string)
  description = "CIDR ranges allowed to reach the AKS API server."

  validation {
    condition = (
      length(var.api_server_authorized_ip_ranges) > 0 &&
      alltrue([
        for cidr in var.api_server_authorized_ip_ranges : cidr != "0.0.0.0/0" && cidr != "::/0"
      ])
    )
    error_message = "Set at least one API server CIDR and do not allow the public internet."
  }
}
