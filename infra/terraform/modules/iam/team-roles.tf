resource "aws_iam_role" "team" {
  for_each = toset([
    "developer",
    "qa",
    "devops"
  ])

  name = "opsdesk-${each.key}-access-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"

    Statement = [{
      Effect = "Allow"

      Principal = {
        AWS = var.team_trusted_user_arn
      }

      Action = "sts:AssumeRole"
    }]
  })
}