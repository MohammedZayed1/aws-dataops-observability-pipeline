

# Security Group for Worker EC2 Instances

resource "aws_security_group" "worker" {
  name        = "${var.project_name}-worker-sg"
  description = "Security group for project worker instances"
  vpc_id      = aws_vpc.main.id

  ingress {
    description     = "Allow Prometheus to scrape Node Exporter"
    from_port       = 9100
    to_port         = 9100
    protocol        = "tcp"
    security_groups = [aws_security_group.ec2.id]
  }

  egress {
    description = "Allow outbound traffic"
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = {
    Name = "${var.project_name}-worker-sg"
  }
}


# Worker EC2 Instances

locals {
  worker_subnets = {
    worker_1 = aws_subnet.public[1].id
    worker_2 = aws_subnet.public[2].id
  }
}

resource "aws_instance" "worker" {
  for_each = local.worker_subnets

  ami                  = var.worker_ami_id
  instance_type        = var.worker_instance_type
  subnet_id            = each.value
  iam_instance_profile = aws_iam_instance_profile.worker.name

  vpc_security_group_ids = [
    aws_security_group.worker.id
  ]

  user_data                   = file("${path.module}/user_data_workers.sh")
  user_data_replace_on_change = false

  associate_public_ip_address = true

  metadata_options {
    http_endpoint = "enabled"
    http_tokens   = "required"
  }

  root_block_device {
    volume_size           = 8
    volume_type           = "gp3"
    encrypted             = true
    delete_on_termination = true
  }

  tags = {
    Name = "${var.project_name}-${each.key}"
    Role = "worker"
  }

  lifecycle {
    ignore_changes = [user_data]
  }
}
