# Read existing AWS account and region

data "aws_caller_identity" "current" {}

data "aws_region" "current" {}

# Create CloudWatch log group

resource "aws_cloudwatch_log_group" "runner" {
  name              = "/aws/codebuild/${var.project_name}"
  retention_in_days = 7
}

# Create IAM role for CodeBuild

resource "aws_iam_role" "runner" {
  name = "opsdesk-codebuild-runner-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"

    Statement = [{
      Effect = "Allow"

      Principal = {
        Service = "codebuild.amazonaws.com"
      }

      Action = "sts:AssumeRole"

      Condition = {
        StringEquals = {
          "aws:SourceAccount" = data.aws_caller_identity.current.account_id
        }

        ArnEquals = {
          "aws:SourceArn" = "arn:aws:codebuild:${data.aws_region.current.region}:${data.aws_caller_identity.current.account_id}:project/${var.project_name}"
        }
      }
    }]
  })
}

# CloudWatch and VPC permissions

resource "aws_iam_role_policy" "runner" {
  name = "opsdesk-codebuild-runner-policy"
  role = aws_iam_role.runner.name

  policy = jsonencode({
    Version = "2012-10-17"

    Statement = [
      {
        Sid    = "CloudWatchLogs"
        Effect = "Allow"

        Action = [
          "logs:CreateLogStream",
          "logs:PutLogEvents"
        ]

        Resource = "${aws_cloudwatch_log_group.runner.arn}:*"
      },
      {
        Sid    = "ManageNetworkInterfaces"
        Effect = "Allow"

        Action = [
          "ec2:CreateNetworkInterface",
          "ec2:DeleteNetworkInterface",
          "ec2:DescribeNetworkInterfaces",
          "ec2:DescribeDhcpOptions",
          "ec2:DescribeSubnets",
          "ec2:DescribeSecurityGroups",
          "ec2:DescribeVpcs"
        ]

        Resource = "*"
      },
      {
        Sid    = "NetworkInterfacePermission"
        Effect = "Allow"

        Action = [
          "ec2:CreateNetworkInterfacePermission"
        ]

        Resource = "arn:aws:ec2:${data.aws_region.current.region}:${data.aws_caller_identity.current.account_id}:network-interface/*"

        Condition = {
          StringEquals = {
            "ec2:AuthorizedService" = "codebuild.amazonaws.com"
          }

          ArnEquals = {
            "ec2:Subnet" = [
              for subnet in var.private_subnet_ids :
              "arn:aws:ec2:${data.aws_region.current.region}:${data.aws_caller_identity.current.account_id}:subnet/${subnet}"
            ]
          }
        }
      }
    ]
  })
}

# Permission to use GitHub CodeConnection

resource "aws_iam_role_policy" "github_connection" {
  name = "opsdesk-codebuild-connection-policy"
  role = aws_iam_role.runner.name

  policy = jsonencode({
    Version = "2012-10-17"

    Statement = [{
      Effect = "Allow"

      Action = [
        "codeconnections:GetConnection",
        "codeconnections:GetConnectionToken",
        "codeconnections:UseConnection"
      ]


      Resource = var.connection_arn
    }]
  })
}