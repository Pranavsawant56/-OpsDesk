output "attachments_role_arns" {
  description = "S3 IAM role ARNs for each environment"

  value = {
    for env, role in aws_iam_role.attachments :
    env => role.arn
  }
}