provider "aws" {
  region = "ap-south-1"

  default_tags {
    tags = {
      Project     = "OpsDesk"
      ManagedBy   = "Terraform"
      Environment = "Shared"
    }
  }
}
