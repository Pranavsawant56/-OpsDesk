variable "project_name" {
  description = "CodeBuild runner project name"
  type        = string
  default     = "opsdesk-deployment-runner"
}

variable "vpc_id" {
  description = "Existing OpsDesk VPC ID"
  type        = string
}

variable "private_subnet_ids" {
  description = "Private application subnet IDs"
  type        = list(string)
}

variable "cluster_security_group_id" {
  description = "EKS cluster security group ID"
  type        = string
}

variable "github_repository" {
  description = "GitHub repository URL"
  type        = string
}

variable "connection_arn" {
  description = "Existing AWS CodeConnections ARN"
  type        = string
}

variable "github_actor_id" {
  description = "Trusted GitHub account ID"
  type        = string
}