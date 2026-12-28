output "db_address" {
  description = "RDS database hostname"
  value       = aws_db_instance.main.address
}

output "db_port" {
  description = "RDS database port"
  value       = aws_db_instance.main.port
}

output "db_name" {
  description = "Database name"
  value       = aws_db_instance.main.db_name
}

output "db_security_group_id" {
  description = "Database security group ID"
  value       = aws_security_group.database.id
}

output "db_secret_arn" {
  description = "Secrets Manager ARN for RDS master credentials"
  value       = aws_db_instance.main.master_user_secret[0].secret_arn
}

output "attachments_bucket_name" {
  description = "S3 bucket for OpsDesk attachments"
  value       = aws_s3_bucket.attachments.id
}

output "attachments_bucket_arn" {
  description = "ARN of the attachments S3 bucket"
  value       = aws_s3_bucket.attachments.arn
}