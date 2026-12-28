locals {
  oidc_path = trimprefix(
    var.oidc_issuer_url,
    "https://"
  )
}

# 1. Create IAM Policy

resource "aws_iam_policy" "controller" {
  name        = "${var.cluster_name}-alb-controller-policy"
  description = "Permissions for AWS Load Balancer Controller"

  policy = file("${path.module}/iam-policy.json")
}

# 2. Create IAM Role

resource "aws_iam_role" "controller" {
  name = "${var.cluster_name}-alb-controller-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"

    Statement = [{
      Effect = "Allow"

      Principal = {
        Federated = var.oidc_provider_arn
      }

      Action = "sts:AssumeRoleWithWebIdentity"

      Condition = {
        StringEquals = {
          "${local.oidc_path}:aud" = "sts.amazonaws.com"
          "${local.oidc_path}:sub" = "system:serviceaccount:kube-system:aws-load-balancer-controller"
        }
      }
    }]
  })
}

# 3. Attach Policy to Role

resource "aws_iam_role_policy_attachment" "controller" {
  role       = aws_iam_role.controller.name
  policy_arn = aws_iam_policy.controller.arn
}