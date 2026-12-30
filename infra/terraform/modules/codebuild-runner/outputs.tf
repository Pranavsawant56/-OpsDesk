output "project_name" {
  value = aws_codebuild_project.runner.name
}

output "runner_security_group_id" {
  value = aws_security_group.runner.id
}