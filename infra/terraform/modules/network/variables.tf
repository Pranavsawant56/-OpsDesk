variable "vpc_cidr" {
  description = "CIDR block for the OpsDesk VPC"
  type        = string
}

variable "subnets" {
  description = "Subnet configuration for each availability zone"

  type = map(object({
    az          = string
    public_cidr = string
    app_cidr    = string
    db_cidr     = string
  }))
}


