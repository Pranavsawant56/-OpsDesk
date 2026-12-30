output "ecr_role_arn" {
  description = "IAM role ARN for GitHub ECR publishing"
  value       = aws_iam_role.ecr.arn
}

output "deployment_role_arns" {
  description = "IAM role ARNs for environment deployments"

  value = {
    for env, role in aws_iam_role.deployment :
    env => role.arn
  }
}