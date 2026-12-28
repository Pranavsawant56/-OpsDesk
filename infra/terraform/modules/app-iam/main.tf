locals {
  oidc_path = trimprefix(
    var.oidc_issuer_url,
    "https://"
  )
}

# Create IAM roles for application pods

resource "aws_iam_role" "attachments" {
  for_each = var.environments

  name = "opsdesk-${each.key}-s3-role"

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
          "${local.oidc_path}:sub" = "system:serviceaccount:${each.key}:opsdesk-backend"
        }
      }
    }]
  })
}

# Grant S3 permissions to each environment

resource "aws_iam_role_policy" "attachments" {
  for_each = var.environments

  name = "opsdesk-${each.key}-s3-policy"
  role = aws_iam_role.attachments[each.key].name

  policy = jsonencode({
    Version = "2012-10-17"

    Statement = [{
      Effect = "Allow"

      Action = [
        "s3:GetObject",
        "s3:PutObject",
        "s3:DeleteObject"
      ]

      Resource = "${var.attachments_bucket_arn}/${each.key}/*"
    }]
  })
}