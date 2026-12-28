variable "name_prefix" {
  description = "Prefix for IAM resource names"
  type        = string
}

variable "team_trusted_user_arn" {
  description = "IAM user allowed to assume team roles for testing"
  type        = string
}