# Create CodeBuild project

resource "aws_codebuild_project" "runner" {
  name         = var.project_name
  description  = "Temporary GitHub Actions deployment runner"
  service_role = aws_iam_role.runner.arn

  build_timeout          = 20
  queued_timeout         = 15
  concurrent_build_limit = 1

  artifacts {
    type = "NO_ARTIFACTS"
  }

  environment {
    compute_type                = "BUILD_GENERAL1_SMALL"
    image                       = "aws/codebuild/standard:7.0"
    type                        = "LINUX_CONTAINER"
    image_pull_credentials_type = "CODEBUILD"
    privileged_mode             = false
  }

  source {
    type     = "GITHUB"
    location = var.github_repository

    auth {
      type     = "CODECONNECTIONS"
      resource = var.connection_arn
    }
  }

  vpc_config {
    vpc_id  = var.vpc_id
    subnets = var.private_subnet_ids

    security_group_ids = [
      aws_security_group.runner.id
    ]
  }

  logs_config {
    cloudwatch_logs {
      status     = "ENABLED"
      group_name = aws_cloudwatch_log_group.runner.name
    }
  }

  depends_on = [
    aws_iam_role_policy.runner,
    aws_iam_role_policy.github_connection,
    aws_vpc_security_group_ingress_rule.runner_to_eks,
    aws_vpc_security_group_egress_rule.https
  ]
}

# Create webhook for GitHub Actions

resource "aws_codebuild_webhook" "runner" {
  project_name = aws_codebuild_project.runner.name
  build_type   = "BUILD"

  filter_group {
    filter {
      type    = "EVENT"
      pattern = "WORKFLOW_JOB_QUEUED"
    }

    filter {
      type    = "ACTOR_ACCOUNT_ID"
      pattern = "^${var.github_actor_id}$"
    }

    filter {
      type    = "WORKFLOW_NAME"
      pattern = "^(OpsDesk Runner Test|OpsDesk Deployment)$"
    }
  }
}