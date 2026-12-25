# AWS Glue Data Catalog Database

resource "aws_glue_catalog_database" "data_lake" {
  name        = "${replace(var.project_name, "-", "_")}_${var.environment}"
  description = "Data Catalog database for the AWS DataOps Observability Pipeline"

  catalog_id = data.aws_caller_identity.current.account_id
}


# --------------------------------------------------
# Upload Glue ETL Script to S3
# --------------------------------------------------

resource "aws_s3_object" "glue_script" {
  bucket = aws_s3_bucket.data_lake.id
  key    = "scripts/transform_logs.py"
  source = "${path.module}/../glue/scripts/transform_logs.py"

  etag = filemd5("${path.module}/../glue/scripts/transform_logs.py")

  tags = {
    Name        = "Glue ETL Transformation Script"
    Environment = var.environment
    Project     = var.project_name
  }
}


# --------------------------------------------------
# AWS Glue ETL Job
# --------------------------------------------------

resource "aws_glue_job" "log_transformation" {
  count = var.enable_glue_job ? 1 : 0

  name     = "${var.project_name}-${var.environment}-log-transformation"
  role_arn = aws_iam_role.glue.arn

  glue_version = "5.0"

  command {
    name            = "glueetl"
    script_location = "s3://${aws_s3_bucket.data_lake.id}/${aws_s3_object.glue_script.key}"
    python_version  = "3"
  }

  default_arguments = {
    "--job-language"                     = "python"
    "--SOURCE_BUCKET"                    = aws_s3_bucket.data_lake.id
    "--SOURCE_PREFIX"                    = "logs/"
    "--TARGET_PREFIX"                    = "curated/"
    "--enable-metrics"                   = "true"
    "--enable-continuous-cloudwatch-log" = "true"
  }

  execution_property {
    max_concurrent_runs = 1
  }

  worker_type       = "G.1X"
  number_of_workers = 2

  timeout     = 60
  max_retries = 0

  tags = {
    Name        = "${var.project_name}-glue-job"
    Environment = var.environment
    Project     = var.project_name
  }
}
