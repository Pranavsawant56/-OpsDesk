# 1. Database Subnet Group

resource "aws_db_subnet_group" "main" {
  name       = "opsdesk-db-subnets"
  subnet_ids = var.db_subnet_ids

  tags = {
    Name = "opsdesk-db-subnets"
  }
}

# 2. Database Security Group

resource "aws_security_group" "database" {
  name        = "opsdesk-db-sg"
  description = "Security group for OpsDesk RDS"
  vpc_id      = var.vpc_id

  tags = {
    Name = "opsdesk-db-sg"
  }
}

# 3. Allow database traffic from EKS

resource "aws_vpc_security_group_ingress_rule" "eks_to_db" {
  security_group_id            = aws_security_group.database.id
  referenced_security_group_id = var.eks_security_group_id

  ip_protocol = "tcp"
  from_port   = 3306
  to_port     = 3306

  description = "Allow MariaDB access from EKS"
}

# 4. RDS MariaDB Instance

resource "aws_db_instance" "main" {
  identifier     = "opsdesk-db"
  engine         = "mariadb"
  engine_version = "10.11.20"
  instance_class = "db.t4g.micro"

  allocated_storage = 20
  storage_type      = "gp3"
  storage_encrypted = true

  db_name  = "opsdesk"
  username = "opsdeskadmin"

  manage_master_user_password = true

  port = 3306

  db_subnet_group_name   = aws_db_subnet_group.main.name
  vpc_security_group_ids = [aws_security_group.database.id]

  publicly_accessible = false
  multi_az            = false

  backup_retention_period    = 1
  auto_minor_version_upgrade = true

  deletion_protection       = false
  skip_final_snapshot       = false
  final_snapshot_identifier = "opsdesk-db-final"

  tags = {
    Name = "opsdesk-db"
  }
}