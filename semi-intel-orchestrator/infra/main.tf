provider "aws" {
  region = var.aws_region
}

# 1. AWS Secrets Manager
resource "aws_secretsmanager_secret" "platform_secrets" {
  name = "semi-intel-platform-secrets"
  description = "API Keys and DB Creds for Semi Intel Platform"
}

resource "aws_secretsmanager_secret_version" "platform_secrets_val" {
  secret_id     = aws_secretsmanager_secret.platform_secrets.id
  secret_string = jsonencode({
    ANTHROPIC_API_KEY = "placeholder-change-me"
    DB_PASSWORD       = "placeholder-change-me"
  })
}

# 2. PostgreSQL (RDS)
resource "aws_db_instance" "postgres" {
  allocated_storage    = 20
  engine              = "postgres"
  engine_version      = "15.4"
  instance_class      = "db.t3.micro"
  db_name             = "semi_intel_db"
  username            = "postgres"
  password            = "placeholder-change-me" # In prod, inject this from variable
  skip_final_snapshot = true
}