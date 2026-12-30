# Read the existing GitHub OIDC provider

data "aws_iam_openid_connect_provider" "github" {
  url = "https://token.actions.githubusercontent.com"
}

# IAM role for pushing Docker images to ECR

resource "aws_iam_role" "ecr" {
  name = "opsdesk-github-ecr-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"

    Statement = [{
      Effect = "Allow"

      Principal = {
        Federated = data.aws_iam_openid_connect_provider.github.arn
      }

      Action = "sts:AssumeRoleWithWebIdentity"

      Condition = {
        StringEquals = {
          "token.actions.githubusercontent.com:aud" = "sts.amazonaws.com"
          "token.actions.githubusercontent.com:sub" = "${var.github_oidc_subject_prefix}:ref:refs/heads/main"
        }
      }
    }]
  })
}

# IAM roles for environment deployments

resource "aws_iam_role" "deployment" {
  for_each = var.environments

  name = "opsdesk-github-${each.key}-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"

    Statement = [{
      Effect = "Allow"

      Principal = {
        Federated = data.aws_iam_openid_connect_provider.github.arn
      }

      Action = "sts:AssumeRoleWithWebIdentity"

      Condition = {
        StringEquals = {
          "token.actions.githubusercontent.com:aud" = "sts.amazonaws.com"
          "token.actions.githubusercontent.com:sub" = "${var.github_oidc_subject_prefix}:environment:${each.key}"
        }
      }
    }]
  })
}

# Read existing ECR repositories

data "aws_ecr_repository" "app" {
  for_each = toset([
    "opsdesk-backend",
    "opsdesk-frontend"
  ])

  name = each.key
}

# ECR permissions for GitHub Actions

resource "aws_iam_role_policy" "ecr" {
  name = "opsdesk-github-ecr-policy"
  role = aws_iam_role.ecr.name

  policy = jsonencode({
    Version = "2012-10-17"

    Statement = [
      {
        Effect   = "Allow"
        Action   = ["ecr:GetAuthorizationToken"]
        Resource = "*"
      },
      {
        Effect = "Allow"

        Action = [
          "ecr:BatchCheckLayerAvailability",
          "ecr:InitiateLayerUpload",
          "ecr:UploadLayerPart",
          "ecr:CompleteLayerUpload",
          "ecr:PutImage",
          "ecr:BatchGetImage",
          "ecr:DescribeImages"
        ]

        Resource = [
          for repo in data.aws_ecr_repository.app : repo.arn
        ]
      }
    ]
  })
}

# Read existing EKS cluster

data "aws_eks_cluster" "main" {
  name = var.cluster_name
}

# EKS permissions for deployment roles

resource "aws_iam_role_policy" "deployment" {
  for_each = var.environments

  name = "opsdesk-github-${each.key}-policy"
  role = aws_iam_role.deployment[each.key].name

  policy = jsonencode({
    Version = "2012-10-17"

    Statement = [{
      Effect   = "Allow"
      Action   = ["eks:DescribeCluster"]
      Resource = data.aws_eks_cluster.main.arn
    }]
  })
}

# EKS access entries for GitHub deployment roles

resource "aws_eks_access_entry" "github" {
  for_each = var.environments

  cluster_name  = data.aws_eks_cluster.main.name
  principal_arn = aws_iam_role.deployment[each.key].arn

  kubernetes_groups = [
    "opsdesk-ci-${each.key}"
  ]

  type = "STANDARD"
}