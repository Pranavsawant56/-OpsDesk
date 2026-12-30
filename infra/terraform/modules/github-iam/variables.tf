variable "github_repository" {
  description = "GitHub repository owner and name"
  type        = string
}

variable "github_oidc_subject_prefix" {
  description = "Trusted GitHub OIDC repository identity"
  type        = string
}

variable "cluster_name" {
  description = "EKS cluster name"
  type        = string
}

variable "environments" {
  description = "Deployment environments"
  type        = set(string)
  default     = ["dev", "staging", "prod"]
}