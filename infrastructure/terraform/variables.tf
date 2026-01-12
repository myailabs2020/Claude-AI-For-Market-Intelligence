variable "aws_region" {
  default = "us-east-1"
}

variable "environment" {
  default = "staging"
}

variable "db_username" {
  default = "admin"
}

variable "db_password" {
  sensitive = true
}