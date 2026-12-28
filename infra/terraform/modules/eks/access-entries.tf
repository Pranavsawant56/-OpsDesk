locals {
  team_kubernetes_groups = {
    developer = "opsdesk-developers"
    qa        = "opsdesk-qa"
    devops    = "opsdesk-devops"
  }
}

resource "aws_eks_access_entry" "team" {
  for_each = var.team_role_arns

  cluster_name      = aws_eks_cluster.main.name
  principal_arn     = each.value
  kubernetes_groups = [local.team_kubernetes_groups[each.key]]
  type              = "STANDARD"
}