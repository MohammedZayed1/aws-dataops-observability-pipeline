# Kinesis Data Firehose Delivery Stream

resource "aws_kinesis_firehose_delivery_stream" "journal_to_s3" {
  name        = "${var.project_name}-${var.environment}-firehose"
  destination = "extended_s3"

  # Existing Kinesis Data Stream as the source

  kinesis_source_configuration {
    kinesis_stream_arn = data.aws_kinesis_stream.journal.arn
    role_arn           = aws_iam_role.firehose.arn
  }

  # S3 destination

  extended_s3_configuration {
    role_arn   = aws_iam_role.firehose.arn
    bucket_arn = aws_s3_bucket.data_lake.arn

    prefix              = "logs/year=!{timestamp:yyyy}/month=!{timestamp:MM}/day=!{timestamp:dd}/"
    error_output_prefix = "errors/!{firehose:error-output-type}/"

    buffering_size     = 5
    buffering_interval = 300

    compression_format = "UNCOMPRESSED"

    s3_backup_mode = "Disabled"
  }

  tags = {
    Name        = "${var.project_name}-${var.environment}-firehose"
    Environment = var.environment
    Project     = var.project_name
    ManagedBy   = "Terraform"
  }

  depends_on = [
    aws_iam_role_policy.firehose
  ]
}
