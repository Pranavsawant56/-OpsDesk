terraform {
  backend "s3" {
    bucket       = "opsdesk-tfstate-93db27ddd87843a9dd724f588d"
    key          = "platform/terraform.tfstate"
    region       = "ap-south-1"
    encrypt      = true
    use_lockfile = true
  }
}