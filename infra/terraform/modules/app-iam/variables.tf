variable "oidc_provider_arn" {
  description = "EKS OIDC provider ARN"
  type        = string
}

variable "oidc_issuer_url" {
  description = "EKS OIDC issuer URL"
  type        = string
}

variable "attachments_bucket_arn" {
  description = "S3 attachments bucket ARN"
  type        = string
}

variable "environments" {
  description = "OpsDesk application environments"
  type        = set(string)
}