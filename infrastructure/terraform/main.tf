terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.aws_region
}

# 1. VPC Configuration
module "vpc" {
  source = "terraform-aws-modules/vpc/aws"

  name = "semi-intel-vpc"
  cidr = "10.0.0.0/16"

  azs             = ["us-east-1a", "us-east-1b"]
  private_subnets = ["10.0.1.0/24", "10.0.2.0/24"]
  public_subnets  = ["10.0.101.0/24", "10.0.102.0/24"]

  enable_nat_gateway = true
  single_nat_gateway = true # Save costs in staging

  tags = {
    Environment = var.environment
    Project     = "Semi-Intel-Platform"
  }
}

# 2. EKS Cluster
module "eks" {
  source  = "terraform-aws-modules/eks/aws"
  version = "~> 20.0"

  cluster_name    = "semi-intel-cluster-${var.environment}"
  cluster_version = "1.29"

  vpc_id     = module.vpc.vpc_id
  subnet_ids = module.vpc.private_subnets

  eks_managed_node_groups = {
    default = {
      min_size     = 2
      max_size     = 5
      desired_size = 2

      instance_types = ["t3.medium"] # Cost effective
    }
    # Separate Node Group for AI/Worker workloads if needed
    workers = {
      min_size = 1
      max_size = 3
      desired_size = 1
      instance_types = ["t3.large"]
    }
  }

  tags = {
    Environment = var.environment
  }
}

# 3. Redis (ElastiCache)
resource "aws_elasticache_cluster" "redis" {
  cluster_id           = "semi-intel-redis-${var.environment}"
  engine               = "redis"
  node_type            = "cache.t3.micro"
  num_cache_nodes      = 1
  parameter_group_name = "default.redis7"
  port                 = 6379
  subnet_group_name    = module.vpc.elasticache_subnet_group_name
}

# 4. Postgres (RDS)
resource "aws_db_instance" "default" {
  allocated_storage    = 20
  db_name              = "semi_intel_db"
  engine               = "postgres"
  engine_version       = "15.4"
  instance_class       = "db.t3.micro"
  username             = var.db_username
  password             = var.db_password
  parameter_group_name = "default.postgres15"
  skip_final_snapshot  = true
  vpc_security_group_ids = [module.vpc.default_security_group_id]
}