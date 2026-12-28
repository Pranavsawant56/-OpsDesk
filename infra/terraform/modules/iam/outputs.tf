output "cluster_role_arn" {
  value = aws_iam_role.eks_cluster.arn

  depends_on = [
    aws_iam_role_policy_attachment.eks_cluster
  ]
}

output "node_role_arn" {
  value = aws_iam_role.eks_nodes.arn

  depends_on = [
    aws_iam_role_policy_attachment.eks_worker,
    aws_iam_role_policy_attachment.ecr_pull
  ]
}

output "team_role_arns" {
  value = {
    for name, role in aws_iam_role.team :
    name => role.arn
  }
}