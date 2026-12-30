resource "aws_codeconnections_connection" "github" {
  name          = "opsdesk-github-connection"
  provider_type = "GitHub"
}

output "github_connection_arn" {
  value = aws_codeconnections_connection.github.arn
}