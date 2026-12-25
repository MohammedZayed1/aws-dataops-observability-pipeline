variable "project_name" {
  description = "Name of the project"
  type        = string
  default     = "aws-dataops-observability-pipeline"
}

variable "environment" {
  description = "Deployment environment"
  type        = string
  default     = "dev"
}

variable "aws_region" {
  description = "AWS region where resources will be deployed"
  type        = string
  default     = "eu-central-1"
}

variable "vpc_cidr" {
  description = "CIDR block for the main VPC"
  type        = string
  default     = "10.0.0.0/16"
}

variable "availability_zones" {
  description = "Availability Zones used by the project"
  type        = list(string)
  default     = ["eu-central-1a", "eu-central-1b", "eu-central-1c"]
}

variable "public_subnet_cidrs" {
  description = "CIDR blocks for public subnets"
  type        = list(string)
  default     = ["10.0.1.0/24", "10.0.2.0/24", "10.0.3.0/24"]
}

variable "private_subnet_cidrs" {
  description = "CIDR blocks for private subnets"
  type        = list(string)
  default     = ["10.0.11.0/24", "10.0.12.0/24"]
}

variable "instance_type" {
  description = "EC2 instance type"
  type        = string
  default     = "t3.small"
}

variable "ami_id" {
  description = "AMI ID used for the EC2 instance"
  type        = string
  default     = "ami-009b038a3a0d89866"
}

variable "worker_instance_type" {
  description = "EC2 instance type for worker servers"
  type        = string
  default     = "t3.micro"
}

variable "worker_ami_id" {
  description = "AMI ID currently deployed on the worker instances"
  type        = string
  default     = "ami-0c54d14b0da101ef8"
}

variable "enable_glue_job" {
  description = "Whether to create the AWS Glue ETL job"
  type        = bool
  default     = false
}
