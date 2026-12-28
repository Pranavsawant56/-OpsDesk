variable "admin_public_cidr" {
  description = "Trusted public IPv4 address for EKS API access"
  type        = string

  validation {
    condition = (
      can(cidrnetmask(var.admin_public_cidr)) &&
      endswith(var.admin_public_cidr, "/32")
    )
    error_message = "Provide a valid IPv4 address with a /32 prefix."
  }
}