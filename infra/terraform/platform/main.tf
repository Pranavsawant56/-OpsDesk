# Network Module

module "network" {
  source   = "../modules/network"
  vpc_cidr = "10.20.0.0/16"

  subnets = {
    a = {
      az          = "ap-south-1a"
      public_cidr = "10.20.0.0/24"
      app_cidr    = "10.20.16.0/20"
      db_cidr     = "10.20.48.0/24"
    }

    b = {
      az          = "ap-south-1b"
      public_cidr = "10.20.1.0/24"
      app_cidr    = "10.20.32.0/20"
      db_cidr     = "10.20.49.0/24"
    }
  }
}

# IAM Module

module "iam" {
  source      = "../modules/iam"
  name_prefix = "opsdesk"

  team_trusted_user_arn = "arn:aws:iam::305641779613:user/pranav"
}

module "ecr" {
  source = "../modules/ecr"

  repository_names = [
    "opsdesk-frontend",
    "opsdesk-backend"
  ]
}

# EKS Module

module "eks" {
  source             = "../modules/eks"
  cluster_name       = "opsdesk-eks"
  kubernetes_version = "1.36"
  cluster_role_arn   = module.iam.cluster_role_arn
  subnet_ids         = module.network.private_app_subnet_ids
  admin_public_cidr  = var.admin_public_cidr

  node_role_arn  = module.iam.node_role_arn
  team_role_arns = module.iam.team_role_arns
}

module "data" {
  source = "../modules/data"

  vpc_id                = module.network.vpc_id
  db_subnet_ids         = module.network.private_db_subnet_ids
  eks_security_group_id = module.eks.cluster_security_group_id
}


module "app_iam" {
  source = "../modules/app-iam"

  oidc_provider_arn      = module.eks.oidc_provider_arn
  oidc_issuer_url        = module.eks.oidc_issuer_url
  attachments_bucket_arn = module.data.attachments_bucket_arn

  environments = [
    "dev",
    "staging",
    "prod"
  ]
}

module "load_balancer" {
  source = "../modules/load-balancer"

  cluster_name      = module.eks.cluster_name
  oidc_provider_arn = module.eks.oidc_provider_arn
  oidc_issuer_url   = module.eks.oidc_issuer_url
}


module "github_iam" {
  source = "../modules/github-iam"

  github_repository          = var.github_repository
  github_oidc_subject_prefix = var.github_oidc_subject_prefix

  cluster_name = module.eks.cluster_name

  environments = ["dev", "staging", "prod"]
}



module "codebuild_runner" {
  source = "../modules/codebuild-runner"

  project_name = "opsdesk-deployment-runner"

  vpc_id                    = module.network.vpc_id
  private_subnet_ids        = module.network.private_app_subnet_ids
  cluster_security_group_id = module.eks.cluster_security_group_id

  github_repository = "https://github.com/${var.github_repository}.git"
  github_actor_id   = "132139519"

  connection_arn = aws_codeconnections_connection.github.arn
}