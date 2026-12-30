# Security group for CodeBuild runner

resource "aws_security_group" "runner" {
  name        = "opsdesk-codebuild-runner-sg"
  description = "Security group for CodeBuild deployment runner"
  vpc_id      = var.vpc_id

  tags = {
    Name = "opsdesk-codebuild-runner-sg"
  }
}

# Allow outgoing HTTPS traffic

resource "aws_vpc_security_group_egress_rule" "https" {
  security_group_id = aws_security_group.runner.id

  description = "Allow outbound HTTPS"
  cidr_ipv4   = "0.0.0.0/0"
  ip_protocol = "tcp"

  from_port = 443
  to_port   = 443
}

# Allow CodeBuild to access the EKS API

resource "aws_vpc_security_group_ingress_rule" "runner_to_eks" {
  security_group_id            = var.cluster_security_group_id
  referenced_security_group_id = aws_security_group.runner.id

  description = "Allow CodeBuild runner to access EKS"
  ip_protocol = "tcp"

  from_port = 443
  to_port   = 443
}