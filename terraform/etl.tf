
# --------------------------------------------------
# ETL EC2 - Amazon Linux 2023 AMI
# --------------------------------------------------

data "aws_ami" "etl_amazon_linux" {
  most_recent = true
  owners      = ["amazon"]

  filter {
    name   = "name"
    values = ["al2023-ami-2023.*-kernel-*-x86_64"]
  }

  filter {
    name   = "architecture"
    values = ["x86_64"]
  }

  filter {
    name   = "virtualization-type"
    values = ["hvm"]
  }
}

# --------------------------------------------------
# ETL IAM Role
# --------------------------------------------------

resource "aws_iam_role" "etl" {
  name = "${var.project_name}-etl-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"

    Statement = [{
      Effect = "Allow"

      Principal = {
        Service = "ec2.amazonaws.com"
      }

      Action = "sts:AssumeRole"
    }]
  })

  tags = {
    Name        = "${var.project_name}-etl-role"
    Environment = var.environment
    Project     = var.project_name
  }
}

# Systems Manager access

resource "aws_iam_role_policy_attachment" "etl_ssm" {
  role       = aws_iam_role.etl.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

# --------------------------------------------------
# ETL S3 Permissions
# --------------------------------------------------

resource "aws_iam_role_policy" "etl_s3" {
  name = "${var.project_name}-etl-s3-policy"
  role = aws_iam_role.etl.id

  policy = jsonencode({
    Version = "2012-10-17"

    Statement = [
      {
        Sid      = "ListRequiredDataLakePrefixes"
        Effect   = "Allow"
        Action   = ["s3:ListBucket"]
        Resource = aws_s3_bucket.data_lake.arn

        Condition = {
          StringLike = {
            "s3:prefix" = [
              "logs/",
              "logs/*",
              "curated/",
              "curated/*"
            ]
          }
        }
      },
      {
        Sid      = "GetBucketLocation"
        Effect   = "Allow"
        Action   = ["s3:GetBucketLocation"]
        Resource = aws_s3_bucket.data_lake.arn
      },
      {
        Sid      = "ReadRawLogs"
        Effect   = "Allow"
        Action   = ["s3:GetObject"]
        Resource = "${aws_s3_bucket.data_lake.arn}/logs/*"
      },
      {
        Sid      = "ReadETLDeploymentArchives"
        Effect   = "Allow"
        Action   = ["s3:GetObject"]
        Resource = "${aws_s3_bucket.data_lake.arn}/deployment/etl/*"
      },
      {
        Sid      = "CheckCuratedOutputs"
        Effect   = "Allow"
        Action   = ["s3:GetObject"]
        Resource = "${aws_s3_bucket.data_lake.arn}/curated/*"
      },
      {
        Sid    = "WriteCuratedData"
        Effect = "Allow"

        Action = [
          "s3:PutObject",
          "s3:AbortMultipartUpload"
        ]

        Resource = "${aws_s3_bucket.data_lake.arn}/curated/*"
      }
    ]
  })
}

# --------------------------------------------------
# ETL EC2 Instance Profile
# --------------------------------------------------

resource "aws_iam_instance_profile" "etl" {
  name = "${var.project_name}-etl-profile"
  role = aws_iam_role.etl.name

  tags = {
    Name        = "${var.project_name}-etl-profile"
    Environment = var.environment
    Project     = var.project_name
  }
}

# --------------------------------------------------
# ETL Security Group
# --------------------------------------------------

resource "aws_security_group" "etl" {
  name        = "${var.project_name}-etl-sg"
  description = "Security group for the ETL processing instance"
  vpc_id      = aws_vpc.main.id

  # Allow Prometheus on the monitoring EC2 instance to scrape Node Exporter.
  ingress {
    description     = "Allow Node Exporter metrics from monitoring EC2"
    from_port       = 9100
    to_port         = 9100
    protocol        = "tcp"
    security_groups = [aws_security_group.ec2.id]
  }

  egress {
    description = "Allow outbound connections"
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = {
    Name        = "${var.project_name}-etl-sg"
    Environment = var.environment
    Project     = var.project_name
  }
}

# --------------------------------------------------
# ETL EC2 Instance
# --------------------------------------------------

resource "aws_instance" "etl" {
  ami                         = "ami-05d8814b8669e2e2e"
  instance_type               = "t3.small"
  subnet_id                   = aws_subnet.public[0].id
  iam_instance_profile        = aws_iam_instance_profile.etl.name
  vpc_security_group_ids      = [aws_security_group.etl.id]
  associate_public_ip_address = true

  user_data                   = "\n${file("${path.module}/etl_user_data.sh")}"
  user_data_replace_on_change = false

  root_block_device {
    volume_size           = 20
    volume_type           = "gp3"
    encrypted             = true
    delete_on_termination = true
  }

  metadata_options {
    http_endpoint               = "enabled"
    http_tokens                 = "required"
    http_put_response_hop_limit = 1
  }

  tags = {
    Name        = "${var.project_name}-etl"
    Environment = var.environment
    Project     = var.project_name
    Role        = "ETL"
  }

  depends_on = [
    aws_iam_role_policy_attachment.etl_ssm,
    aws_iam_role_policy.etl_s3
  ]
}
