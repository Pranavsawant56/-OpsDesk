variable "cluster_name" {
  type = string
}

variable "kubernetes_version" {
  type = string
}

variable "cluster_role_arn" {
  type = string
}

variable "subnet_ids" {
  type = list(string)
}

variable "admin_public_cidr" {
  type = string
}

variable "node_role_arn" {
  type = string
}
variable "team_role_arns" {
  description = "IAM role ARNs for Kubernetes team access"
  type        = map(string)
}