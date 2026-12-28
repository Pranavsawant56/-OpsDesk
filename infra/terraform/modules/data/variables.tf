variable "vpc_id" {
  description = "VPC ID where the RDS database will be created"
  type        = string
}

variable "db_subnet_ids" {
  description = "Private database subnet IDs"
  type        = list(string)
}

variable "eks_security_group_id" {
  description = "EKS security group allowed to access RDS"
  type        = string
}